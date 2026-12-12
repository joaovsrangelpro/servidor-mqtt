"""Lógica de decisão do yolo_gs.py: publicação única, associação à tag e filtros. Sem rede e sem modelo."""
import json
from pathlib import Path
import tempfile
from unittest import TestCase

from rover.contract import PREFIX, decode_telemetry, encode_telemetry
from rover.mqtt import Packet
import yolo_gs
from yolo_gs import Decider, Det, Mapping, Registry, TagSeen, handle, pick_target

MAP = Path(__file__).resolve().parents[1] / "config" / "yolo_classes.json"
PARAMS = {"conf_quadro_min": .35, "janela_s": 1.5, "min_quadros": 5, "conf_media_min": .55,
          "consistencia_min": .7, "espera_max_s": 30.}


def det(label, conf, box=(200, 150, 400, 400)):
    mapping = Mapping.load(MAP)
    artifact, ok = mapping.resolve(label)
    return Det(label, conf, box, artifact, ok, mapping.is_rock(label))


def packet(name, value, topic=None):
    raw = value.encode() if isinstance(value, str) else json.dumps(value).encode()
    return Packet(topic or PREFIX + name, raw, 1, False, 0.)


class Clock:
    def __init__(self):
        self.t = 100.

    def __call__(self):
        return self.t


def found(decider, tag, ts=1):
    handle(decider, [packet("status", "online"),
                     packet("mission", {"ts": ts, "tags": [{"id": tag, "status": "ENCONTRADA"}]}),
                     packet("state", {"ts": ts, "state": "ARTEFATO_ENCONTRADO"})])


def feed(decider, clock, dets, seconds=2., fps=10, tags=()):
    out = []
    for _ in range(int(seconds * fps)):
        clock.t += 1 / fps
        result = decider.observe(clock.t, dets, list(tags))
        if result:
            out.append(result)
    return out


class DecisionTests(TestCase):
    def setUp(self):
        self.clock = Clock()
        self.decider = Decider(PARAMS, Registry(), "teste", clock=self.clock)

    def test_publishes_once_per_tag_with_contract_payload(self):
        found(self.decider, 4)
        decisions = feed(self.decider, self.clock, [det("cilindro_azul", .9)], seconds=5)
        self.assertEqual(len(decisions), 1)
        d = decisions[0]
        self.assertEqual((d.artifact, d.tag), ("cilindro", 4))
        payload = encode_telemetry("detection", {"artifact": d.artifact, "conf": d.conf, "tag": d.tag})
        self.assertEqual(decode_telemetry("detection", payload)["artifact"], "cilindro")
        self.decider.registry.add(d.key, {"artifact": d.artifact})
        # COLETA, volta para ARTEFATO_ENCONTRADO e novo estado com a mesma tag: nada de novo.
        handle(self.decider, [packet("state", {"ts": 2, "state": "COLETA"})])
        handle(self.decider, [packet("state", {"ts": 3, "state": "BUSCA"})])
        found(self.decider, 4, ts=4)
        self.assertEqual(feed(self.decider, self.clock, [det("cilindro_azul", .9)], seconds=5), [])

    def test_waits_full_window_and_minimum_frames(self):
        found(self.decider, 4)
        self.assertEqual(feed(self.decider, self.clock, [det("cilindro_azul", .9)], seconds=1.2), [])
        self.assertEqual(len(feed(self.decider, self.clock, [det("cilindro_azul", .9)], seconds=.5)), 1)

    def test_no_decision_without_state(self):
        self.assertEqual(feed(self.decider, self.clock, [det("cilindro_azul", .95)], seconds=5), [])

    def test_inconsistent_or_weak_votes_are_not_published(self):
        found(self.decider, 4)
        out = []
        for i in range(40):
            self.clock.t += .1
            label = "cilindro_branco" if i % 2 else "anel_branco"
            out += [d for d in [self.decider.observe(self.clock.t, [det(label, .8)], [])] if d]
        self.assertEqual(out, [])
        weak = Decider(PARAMS, Registry(), "teste", clock=self.clock)
        found(weak, 5)
        self.assertEqual(feed(weak, self.clock, [det("cilindro_azul", .45)], seconds=3), [])

    def test_unconfirmed_object_in_front_blocks_background_cylinder(self):
        found(self.decider, 4)
        front = Det("classe_nova_azul", .9, (100, 50, 500, 470), "argola_pequena", False)
        background = det("cilindro_preto", .9, (550, 200, 600, 260))
        self.assertEqual(feed(self.decider, self.clock, [front, background], seconds=5), [])

    def test_rock_is_never_published_and_episode_stays_open(self):
        found(self.decider, 4)
        rock = det("dado_branco", .95, (100, 50, 500, 470))
        self.assertTrue(rock.rock)
        self.assertFalse(rock.publishable)
        self.assertEqual(feed(self.decider, self.clock, [rock], seconds=5), [])
        self.assertFalse(self.decider.episode.done)
        out = feed(self.decider, self.clock, [det("anel_branco", .8)], seconds=3)
        self.assertEqual([d.artifact for d in out], ["argola_pequena"])

    def test_each_family_publishes_its_artifact_once(self):
        expected = {"cilindro_vermelho": "cilindro", "haste_branca": "hiperboloide", "anel_preto": "argola_pequena",
                    "anel_com_haste_cinza": "argola_grande", "anel_central_azul": "exotico"}
        for tag, (label, artifact) in enumerate(expected.items(), start=1):
            handle(self.decider, [packet("state", {"ts": 10 * tag, "state": "NAVEGACAO"})])
            found(self.decider, tag, ts=10 * tag + 1)
            out = feed(self.decider, self.clock, [det(label, .85)], seconds=3)
            self.assertEqual([(d.artifact, d.tag, d.label) for d in out], [(artifact, tag, label)])
            encode_telemetry("detection", {"artifact": out[0].artifact, "conf": out[0].conf, "tag": tag})

    def test_tag_in_image_selects_its_object(self):
        left = det("anel_azul", .95, (0, 100, 300, 400))
        right = det("cilindro_cinza", .7, (340, 100, 600, 400))
        chosen, seen = pick_target([left, right], [TagSeen(4, (470., 300.))], 4, .35)
        self.assertEqual((chosen.label, seen), ("cilindro_cinza", True))
        found(self.decider, 4)
        decisions = feed(self.decider, self.clock, [left, right], tags=[TagSeen(4, (470., 300.))])
        self.assertEqual([(d.artifact, d.tag_in_image) for d in decisions], [("cilindro", True)])

    def test_retained_state_before_mission_still_gets_tag(self):
        handle(self.decider, [packet("state", {"ts": 1, "state": "ARTEFATO_ENCONTRADO"}),
                              packet("mission", {"ts": 1, "tags": [{"id": 7, "status": "COLETADA"},
                                                                   {"id": 9, "status": "ENCONTRADA"}]}),
                              packet("status", "online")])
        self.assertEqual(self.decider.episode.tag, 9)

    def test_offline_rover_and_leaving_state_cancel(self):
        handle(self.decider, [packet("status", "offline"),
                              packet("state", {"ts": 1, "state": "ARTEFATO_ENCONTRADO"})])
        self.assertIsNone(self.decider.episode)
        found(self.decider, 4)
        feed(self.decider, self.clock, [det("cilindro_azul", .9)], seconds=.5)
        handle(self.decider, [packet("state", {"ts": 2, "state": "BUSCA"})])
        self.assertEqual(feed(self.decider, self.clock, [det("cilindro_azul", .9)], seconds=3), [])

    def test_registry_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "pub.json")
            first = Decider(PARAMS, Registry(path), "h:1", clock=self.clock)
            found(first, 5)
            d = feed(first, self.clock, [det("cilindro_preto", .9)])[0]
            first.registry.add(d.key, {"artifact": d.artifact})
            second = Decider(PARAMS, Registry(path), "h:1", clock=self.clock)
            found(second, 5)
            self.assertTrue(second.episode.done)
            self.assertEqual(feed(second, self.clock, [det("cilindro_preto", .9)]), [])
            other_broker = Decider(PARAMS, Registry(path), "outro:1", clock=self.clock)
            found(other_broker, 5)
            self.assertFalse(other_broker.episode.done)

    def test_definitive_mapping_30_classes(self):
        mapping = Mapping.load(MAP)
        families = {"cilindro": "cilindro", "haste": "hiperboloide", "anel": "argola_pequena",
                    "anel_com_haste": "argola_grande", "anel_central": "exotico", "dado": None}
        colors = {"azul", "branco", "cinza", "preto", "vermelho"}
        self.assertEqual(len(mapping.classes), 30)
        for fam, artifact in families.items():
            members = [n for n in mapping.classes if yolo_gs.family(n) == fam]
            self.assertEqual(len(members), 5, fam)
            suffixes = {n[len(fam) + 1:] for n in members}
            self.assertEqual({{"branca": "branco", "preta": "preto", "vermelha": "vermelho"}.get(c, c)
                              for c in suffixes}, colors, fam)
            for n in members:
                self.assertEqual(mapping.resolve(n), (artifact, artifact is not None), n)
                self.assertEqual(mapping.is_rock(n), fam == "dado", n)
        self.assertEqual(sum(ok for _, ok in mapping.classes.values()), 25)
        self.assertEqual(mapping.summary(), (sorted(set(families.values()) - {None}), []))
        self.assertEqual(mapping.resolve("desconhecida"), (None, False))

    def test_mapping_rejects_invalid_rows(self):
        rows = [{"artefato": "piramide", "confirmado": True},
                {"artefato": "exotico", "rocha": True, "confirmado": True},
                {"artefato": None, "rocha": "sim", "confirmado": True}]
        with tempfile.TemporaryDirectory() as tmp:
            for row in rows:
                bad = Path(tmp, "m.json")
                bad.write_text(json.dumps({"classes": {"x": row}}))
                with self.assertRaises(ValueError, msg=row):
                    Mapping.load(bad)

    def test_family(self):
        self.assertEqual(yolo_gs.family("anel_com_haste_vermelho"), "anel_com_haste")
        self.assertEqual(yolo_gs.family("haste_branca"), "haste")
