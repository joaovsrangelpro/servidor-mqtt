"""Exemplos e restrições das seções 3.1 a 3.3 do contrato da competição."""
import json
from unittest import TestCase
from unittest.mock import patch

from rover.contract import ARENA_TOPIC, PREFIX, Arena, decode_command, decode_telemetry, epoch_ms
from rover.mqtt import MemoryBroker, MemoryClient, publish_command, publish_telemetry
from rover.scenarios import Scenario
from rover.station import Station

TS = 1792650010000


class TelemetryTests(TestCase):
    def test_official_examples_exact_payload_qos_and_retain(self):
        broker = MemoryBroker()
        cases = (
            ("status", "online", b"online", 1, True),
            ("status", "offline", b"offline", 1, True),
            ("state", "IDLE", b'{"ts":1792650010000,"state":"IDLE"}', 1, True),
            ("mode", "MANUAL", b'{"ts":1792650010000,"mode":"MANUAL"}', 1, True),
            ("battery", {"v": 7.82, "pct": 71.0, "i": 1.3},
             b'{"ts":1792650010000,"v":7.82,"pct":71.0,"i":1.3}', 0, False),
            ("detection", {"artifact": "cilindro", "conf": .87},
             b'{"ts":1792650010000,"artifact":"cilindro","conf":0.87}', 1, False),
            ("detection", {"artifact": "cilindro", "conf": .87, "tag": 4},
             b'{"ts":1792650010000,"artifact":"cilindro","conf":0.87,"tag":4}', 1, False),
            ("mission", {"tags": [{"id": 4, "status": "COLETADA"}]},
             b'{"ts":1792650010000,"tags":[{"id":4,"status":"COLETADA"}]}', 1, True),
            ("mission", {"tags": []}, b'{"ts":1792650010000,"tags":[]}', 1, True),
        )
        for name, value, wire, qos, retain in cases:
            with self.subTest(topic=name, value=value):
                self.assertTrue(publish_telemetry(broker, name, value, clock=lambda: TS))
                self.assertEqual(broker.history[-1], (PREFIX + name, wire, qos, retain))
                if name == "status":
                    self.assertEqual(decode_telemetry(name, wire), value)
                else:
                    self.assertIs(type(decode_telemetry(name, wire)["ts"]), int)

    def test_valid_enums(self):
        cases = (
            ("state", "state", ("IDLE", "BUSCA", "NAVEGACAO", "BUSCA_ARTEFATO", "ARTEFATO_ENCONTRADO", "COLETA")),
            ("mode", "mode", ("MANUAL", "AUTONOMO")),
            ("detection", "artifact", ("hiperboloide", "argola_pequena", "argola_grande", "cilindro", "exotico")),
        )
        for name, key, options in cases:
            for option in options:
                with self.subTest(topic=name, value=option):
                    data = {"ts": TS, key: option}
                    if name == "detection":
                        data["conf"] = .5
                    self.assertEqual(decode_telemetry(name, json.dumps(data).encode()), data)
        mission = b'{"ts":1792650010000,"tags":[{"id":3,"status":"ENCONTRADA"},{"id":4,"status":"COLETADA"}]}'
        self.assertEqual(decode_telemetry("mission", mission), json.loads(mission))

    def test_invalid_telemetry_never_publishes(self):
        broker = MemoryBroker()
        cases = (
            ("status", True), ("status", "ONLINE"), ("state", "PARADO"), ("mode", 1), ("mode", "AUTO"),
            ("battery", {"v": 7.82, "pct": 71., "i": 1.3, "simulated": True}),
            ("battery", {"v": "7.82", "pct": 71., "i": 1.3}),
            ("battery", {"v": 7.82, "pct": 101., "i": 1.3}),
            ("battery", {"v": 7.82, "pct": 71., "i": True}),
            ("detection", {"artifact": "circle", "conf": .5}),
            ("detection", {"artifact": "cilindro", "conf": 1.1}),
            ("detection", {"artifact": "cilindro", "conf": float("nan")}),
            ("detection", {"artifact": "cilindro", "conf": .5, "tag": None}),
            ("detection", {"artifact": "cilindro", "conf": .5, "tag": "4"}),
            ("mission", {"tags": {}}), ("mission", {"tags": [4]}),
            ("mission", {"tags": [{"id": 4, "state": "COLETADA"}]}),
            ("mission", {"tags": [{"id": False, "status": "COLETADA"}]}),
            ("mission", {"tags": [{"id": 4, "status": "DESCARREGADA"}]}),
            ("mission", {"tags": [{"id": 4, "status": "ENCONTRADA"}, {"id": 4, "status": "COLETADA"}]}),
            ("mission", {"ts": TS, "tags": []}),
        )
        for name, value in cases:
            with self.subTest(topic=name, value=value), self.assertRaises(ValueError):
                publish_telemetry(broker, name, value, clock=lambda: TS)
        self.assertFalse(broker.history)

    def test_decoding_requires_exact_json_and_integer_timestamps(self):
        for wire in (b"IDLE", b'{"state":"IDLE"}', b'{"ts":true,"state":"IDLE"}',
                     b'{"ts":1.0,"state":"IDLE"}', b'{"ts":"1","state":"IDLE"}',
                     b'{"ts":-1,"state":"IDLE"}', b'{"ts":9007199254740992,"state":"IDLE"}',
                     b'{"ts":1,"state":"IDLE","state":"BUSCA"}',
                     b'{"ts":1,"state":"IDLE","mode":"MANUAL"}', b'{"ts":1,"state":"\xff"}',
                     '{"ts":1,"state":"IDLE"}'.encode("utf-16")):
            with self.subTest(wire=wire), self.assertRaises(ValueError):
                decode_telemetry("state", wire)

    def test_agent_samples_wall_clock_at_each_publication(self):
        sim = Scenario()
        sim.agent.wall_clock = iter((TS, TS + 1, TS + 2, TS + 3)).__next__
        sim.agent.tick(now=0.025, now_ms=sim.timestamp)
        published = {topic.removeprefix(PREFIX): json.loads(payload)["ts"]
                     for topic, payload, *_ in sim.broker.history if topic.startswith(PREFIX) and payload != b"online"}
        self.assertEqual(published, {"state": TS, "mode": TS + 1, "mission": TS + 2, "battery": TS + 3})


class CommandTests(TestCase):
    def test_reference_and_team_command_serialization(self):
        broker = MemoryBroker()
        cases = (
            ("vel", {"linear": .4, "angular": -1}, b'{"ts":1792650010000,"linear":0.4,"angular":-1}', 0),
            ("stop", {}, b'{"ts":1792650010000}', 1),
            ("mode", {"mode": "AUTONOMO"}, b'{"ts":1792650010000,"mode":"AUTONOMO"}', 1),
            ("arm", {"joints": [40, 30, 120]}, b'{"ts":1792650010000,"joints":[40,30,120]}', 0),
            ("arm", {"joints": [30, 30, 120], "preset": "Coleta"},
             b'{"ts":1792650010000,"joints":[30,30,120],"preset":"Coleta"}', 1),
            ("gripper", {"action": "open"}, b'{"ts":1792650010000,"action":"open"}', 1),
            ("arm_joint", {"joint": "pa", "angle": 45}, b'{"ts":1792650010000,"joint":"pa","angle":45}', 1),
            ("arm_preset", {"preset": "READY"}, b'{"ts":1792650010000,"preset":"READY"}', 1),
        )
        for name, value, wire, qos in cases:
            with self.subTest(topic=name, value=value):
                self.assertTrue(publish_command(broker, name, value, clock=lambda: TS))
                self.assertEqual(broker.history[-1], (PREFIX + "cmd/" + name, wire, qos, False))
                self.assertEqual(decode_command(name, wire, TS)[1], TS)
        self.assertFalse(broker.retained)

    def test_invalid_command_does_not_reach_broker(self):
        broker = MemoryBroker()
        cases = (
            ("vel", {"linear": 1, "angular": 0, "ts": TS}), ("vel", {"linear": True, "angular": 0}),
            ("stop", {"foo": False}), ("mode", {"mode": "AUTO"}),
            ("arm", {"joints": []}), ("arm", {"joints": {"pa": 40, "avanco": 30, "elevacao": 120}}),
            ("arm", {"joints": [40, 30, 181]}), ("arm", {"joints": [40, "30", 120]}),
            ("arm", {"joints": [40, 30, 120], "preset": ""}), ("arm", {"preset": "HOME"}),
            ("arm_preset", {"preset": "DESCONHECIDO"}), ("arm_joint", {"joint": "x", "angle": 2}),
            ("gripper", {"action": "toggle"}), ("other", {}),
        )
        for name, value in cases:
            with self.subTest(topic=name, value=value), self.assertRaises(ValueError):
                publish_command(broker, name, value, clock=lambda: TS)
        self.assertFalse(broker.history)

    def test_ground_station_stamps_command_at_send_and_rejects_old_browser_input(self):
        broker = MemoryBroker()
        station = Station(MemoryClient(broker, ()), {})
        request = {"name": "vel", "source": "browser", "seq": 1, "issued_ms": TS - 251,
                   "payload": {"linear": .4, "angular": 0}}
        with patch("rover.contract.time.time_ns", return_value=TS * 1_000_000 + 999_999):
            self.assertEqual(epoch_ms(), TS)
            with self.assertRaisesRegex(ValueError, "expirou"):
                station.control(request)
            self.assertFalse(broker.history)
            station.control(request | {"issued_ms": TS - 250})
        self.assertEqual(broker.history[-1], (PREFIX + "cmd/vel", b'{"ts":1792650010000,"linear":0.4,"angular":0}',
                                              0, False))

    def test_collection_panel_exposes_two_rotational_joints_with_contract_ids(self):
        """Painel "Mecanismo de coleta": pá inferior (Q1) = "pa", pá superior (Q2) = "elevacao", sem "avanco"."""
        from html.parser import HTMLParser
        from pathlib import Path

        class Panel(HTMLParser):
            def __init__(self):
                super().__init__()
                self.options, self.presets, self.headings, self._tag, self._value = [], [], [], None, None

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                self._tag, self._value = tag, attrs.get("value")
                if "data-preset" in attrs:
                    self.presets.append(attrs["data-preset"])

            def handle_data(self, data):
                if self._tag == "option" and data.strip():
                    self.options.append((self._value, data.strip()))
                elif self._tag == "h2" and data.strip():
                    self.headings.append(data.strip())
                self._tag = None

        panel = Panel()
        panel.feed((Path(__file__).parents[1] / "rover" / "ui" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("Mecanismo de coleta", panel.headings)
        self.assertNotIn("Pá e vassoura", panel.headings)
        joints = [(v, t) for v, t in panel.options if t.startswith("Rotação da pá")]
        self.assertEqual(joints, [("pa", "Rotação da pá inferior"), ("elevacao", "Rotação da pá superior")])
        self.assertNotIn("avanco", [v for v, _ in panel.options])
        self.assertEqual(panel.presets, ["HOME", "READY", "COLLECT", "TRANSPORT", "RELEASE"])

        broker = MemoryBroker()
        station = Station(MemoryClient(broker, ()), {})
        with patch("rover.contract.time.time_ns", return_value=TS * 1_000_000):
            for joint, _ in joints:
                station.control({"name": "arm_joint", "payload": {"joint": joint, "angle": 80}})
                self.assertEqual(broker.history[-1], (PREFIX + "cmd/arm_joint",
                                                      b'{"ts":1792650010000,"joint":"%s","angle":80}' % joint.encode(),
                                                      1, False))
            for preset in panel.presets:
                station.control({"name": "arm_preset", "payload": {"preset": preset}})
                self.assertEqual(broker.history[-1], (PREFIX + "cmd/arm_preset",
                                                      b'{"ts":1792650010000,"preset":"%s"}' % preset.encode(), 1, False))
        self.assertFalse(broker.retained)

    def test_agent_actuates_reference_arm_and_local_controls(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.send("arm", joints=[40, 30, 120], preset="Coleta")
        sim.step()
        self.assertEqual(sim.agent.collector.goal, {"pa": 40, "avanco": 30, "elevacao": 120})
        sim.send("arm_preset", preset="READY")
        sim.step()
        self.assertEqual(sim.agent.collector.goal, sim.cfg.presets["READY"])
        position = sim.agent.collector.position.copy()
        sim.send("arm_joint", joint="pa", angle=45)
        sim.step()
        self.assertEqual(sim.agent.collector.goal, position | {"pa": 45})


class ArenaTests(TestCase):
    def test_official_example_and_empty_manifest(self):
        data = {"round": 3, "round_id": 12, "active": "rover03", "run": "RUNNING",
                "elapsed_ms": 125300, "t_ref": 1792650000000, "ts": TS, "time_limit_ms": 600000,
                "points": 14, "void": False,
                "manifest": [{"tag": 1, "artifact": "cilindro", "artifact_name": "Cilindro 1",
                              "detected": 1, "unloaded": 3, "bonus": None, "removed": None}]}

        def read(change):
            return Arena.decode(json.dumps(data | change).encode())

        arena = read({})
        self.assertEqual(arena.points, 14)
        self.assertEqual(arena.elapsed(TS), 135300)
        self.assertTrue(arena.running(TS))
        self.assertEqual(arena.manifest[0].name, "Cilindro 1")
        self.assertEqual(arena.manifest[0].detection_points, 1)
        self.assertEqual(arena.manifest[0].discharge_points, 3)
        self.assertIsNone(arena.manifest[0].autonomy_bonus)
        self.assertTrue(arena.permits(1, "cilindro"))
        self.assertFalse(read({"active": "rover04"}).running(TS))
        self.assertFalse(read({"void": True}).running(TS))
        for state in ("IDLE", "PAUSED", "DONE"):
            alternate = read({"run": state, "manifest": []})
            self.assertEqual(alternate.elapsed(TS), 125300)
            self.assertFalse(alternate.running(TS))
            self.assertEqual(alternate.manifest, ())

    def test_agent_and_station_consume_arena_and_preserve_simulation_badge(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.step(30)
        broker = sim.broker
        filters = ((ARENA_TOPIC, 1), (PREFIX + "mission", 1), (PREFIX + "battery", 0))
        station = Station(MemoryClient(broker, filters), {}, sim.agent)
        sim.step(30)
        station.step()
        state = station.snapshot()
        self.assertEqual(state["arena"]["active"], "rover03")
        self.assertEqual(state["arena"]["run"], "RUNNING")
        self.assertEqual(state["arena"]["manifest"][0]["name"], "Cilindro da simulação")
        self.assertEqual(state["mission"]["tags"], [{"id": 11, "status": "ENCONTRADA"}])
        self.assertTrue(state["battery"]["simulated"])
        wire = next(payload for topic, payload, *_ in broker.history if topic == PREFIX + "battery")
        self.assertNotIn("simulated", json.loads(wire))
