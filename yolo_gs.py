"""YOLO na ground station: lê o RTSP local do MediaMTX, detecta artefatos e publica `detection`.

Roda no MacBook, separado da station e do Raspberry Pi. Não abre a câmera do robô.

Modos:
  teste   (padrão) lê o vídeo e o MQTT, decide e mostra, mas NUNCA publica.
  oficial publica uma única `rover/rover03/detection` por artefato (QoS 1, sem retain).

Credenciais: MQTT_HOST, MQTT_PORT, MQTT_TRANSPORT e MQTT_PASSWORD do ambiente, como a station.
A senha nunca é impressa.
"""
import argparse
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".build" / "vision-settings"))
os.environ.setdefault("YOLO_OFFLINE", "1")
# Leitura RTSP sem buffer: TCP, sem fila de entrada, baixa latência.
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS",
                      "rtsp_transport;tcp|fflags;nobuffer|flags;low_delay|max_delay;0")

from rover.config import ARTIFACTS, TEAM, strict_json  # noqa: E402
from rover.contract import (ARENA_TOPIC, PREFIX, STATES, Arena, decode_telemetry,  # noqa: E402
                            encode_telemetry)

LOG = logging.getLogger("yolo_gs")
COLLECTING = ("ARTEFATO_ENCONTRADO", "COLETA")
DEFAULT_MODEL = ROOT / "models" / "rover03_yolo11s_best.pt"
DEFAULT_MAP = ROOT / "config" / "yolo_classes.json"
DEFAULT_REGISTRY = ROOT / ".build" / "yolo_gs_publicados.json"


# --------------------------------------------------------------------------- mapeamento

@dataclass(frozen=True)
class Mapping:
    classes: dict          # nome da classe -> (artefato | None, publicável)
    params: dict
    rocks: frozenset = frozenset()   # classes reconhecidas como rocha: nunca publicadas

    @classmethod
    def load(cls, path, model_names=None):
        raw = strict_json(Path(path).read_text(encoding="utf-8"))
        params = {"conf_quadro_min": .35, "janela_s": 1.5, "min_quadros": 8,
                  "conf_media_min": .55, "consistencia_min": .7, "espera_max_s": 30.} | raw.get("decisao", {})
        classes, rocks = {}, set()
        for name, row in raw["classes"].items():
            artifact, confirmed, rock = row.get("artefato"), row.get("confirmado", False), row.get("rocha", False)
            if artifact is not None and artifact not in ARTIFACTS:
                raise ValueError(f"artefato inválido para {name}: {artifact!r}")
            if type(confirmed) is not bool or type(rock) is not bool:
                raise ValueError(f"confirmado e rocha devem ser true/false em {name}")
            if rock and artifact is not None:
                raise ValueError(f"{name} é rocha: o artefato deve ser null (rocha nunca é publicada)")
            if rock:
                rocks.add(name)
            classes[name] = (artifact, confirmed and artifact is not None)
        if model_names is not None:
            missing = sorted(set(model_names) - classes.keys())
            unknown = sorted(classes.keys() - set(model_names))
            if missing:
                LOG.warning("classes do modelo sem linha no mapeamento (não publicam): %s", missing)
            if unknown:
                LOG.warning("classes no mapeamento que o modelo não tem: %s", unknown)
        return cls(classes, params, frozenset(rocks))

    def resolve(self, label):
        return self.classes.get(label, (None, False))

    def is_rock(self, label):
        return label in self.rocks

    def summary(self):
        ok = sorted({a for a, c in self.classes.values() if c})
        pending = sorted(n for n, (a, c) in self.classes.items() if not c and n not in self.rocks)
        return ok, pending


def family(label):
    for suffix in ("azul", "branco", "branca", "cinza", "preto", "preta", "vermelho", "vermelha"):
        if label.endswith("_" + suffix):
            return label[: -len(suffix) - 1]
    return label


# --------------------------------------------------------------------------- percepção

@dataclass(frozen=True)
class Det:
    label: str
    conf: float
    box: tuple            # x1, y1, x2, y2 em pixels do quadro original
    artifact: str | None
    publishable: bool
    rock: bool = False    # reconhecida como rocha: aparece no preview, nunca é publicada


@dataclass(frozen=True)
class TagSeen:
    id: int
    center: tuple


class Analyzer:
    def __init__(self, weights, mapping, device="auto", conf=.25, stretch=True, apriltag=True, imgsz=640):
        import torch
        from ultralytics import YOLO
        self.model = YOLO(str(weights))
        if device == "auto":
            device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.device, self.conf, self.stretch, self.imgsz = device, conf, stretch, imgsz
        self.mapping = mapping
        self.names = self.model.names
        self.tags = None
        if apriltag:
            try:
                from pupil_apriltags import Detector
                self.tags = Detector(families="tag25h9", quad_decimate=2.0, nthreads=2)
            except ImportError:
                LOG.warning("pupil-apriltags ausente: associação só pela missão do agente")

    def warmup(self):
        import numpy as np
        self.detect(np.zeros((480, 640, 3), np.uint8))

    def detect(self, frame):
        import cv2
        h, w = frame.shape[:2]
        # O dataset foi exportado com "Resize 640x640 (Stretch)": reproduzimos o mesmo esticamento.
        image = cv2.resize(frame, (self.imgsz, self.imgsz)) if self.stretch else frame
        sx, sy = (w / self.imgsz, h / self.imgsz) if self.stretch else (1., 1.)
        result = self.model.predict(image, conf=self.conf, imgsz=self.imgsz, device=self.device, verbose=False)[0]
        dets = []
        for (x1, y1, x2, y2), c, k in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist(),
                                          result.boxes.cls.tolist()):
            label = self.names[int(k)]
            artifact, ok = self.mapping.resolve(label)
            dets.append(Det(label, float(c), (x1*sx, y1*sy, x2*sx, y2*sy), artifact, ok,
                            self.mapping.is_rock(label)))
        return dets

    def apriltags(self, frame):
        if self.tags is None:
            return []
        import cv2
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return [TagSeen(int(t.tag_id), tuple(map(float, t.center)))
                for t in self.tags.detect(gray) if t.decision_margin > 20]


def pick_target(dets, tags, tag_id, conf_min):
    """Escolhe o objeto diante do robô. Considera TODAS as classes, mapeadas ou não,
    para nunca trocar o objeto da frente por outro mais distante só porque ele é publicável."""
    candidates = [d for d in dets if d.conf >= conf_min]
    if not candidates:
        return None, False
    tag = next((t for t in tags if t.id == tag_id), None) if tag_id is not None else None
    if tag is not None:
        tx, ty = tag.center

        def distance(d):
            x1, y1, x2, y2 = d.box
            inside = x1 <= tx <= x2 and y1 <= ty <= y2
            return (0. if inside else min(abs(tx - x1), abs(tx - x2)) / max(1., x2 - x1), -d.conf)
        best = min(candidates, key=distance)
        x1, _, x2, _ = best.box
        return best, x1 - (x2 - x1) * .25 <= tx <= x2 + (x2 - x1) * .25
    # Sem a tag na imagem: o robô parou diante do artefato, então ele é o maior objeto.
    return max(candidates, key=lambda d: (d.box[2]-d.box[0]) * (d.box[3]-d.box[1]) * d.conf), False


# --------------------------------------------------------------------------- decisão

@dataclass
class Episode:
    key: str
    tag: int | None
    started: float
    samples: list = field(default_factory=list)   # (t, voto, publicável, artefato, conf, tag_na_imagem)
    done: bool = False
    warned: set = field(default_factory=set)


@dataclass(frozen=True)
class Decision:
    key: str
    artifact: str
    conf: float
    tag: int | None
    frames: int
    tag_in_image: bool
    label: str = ""       # classe vencedora com a cor (ex.: anel_branco); não vai no payload do contrato


class Registry:
    """Artefatos já publicados. Persistido em disco no modo oficial para sobreviver a reinícios."""
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.items = {}
        if self.path and self.path.exists():
            self.items = json.loads(self.path.read_text(encoding="utf-8"))

    def __contains__(self, key):
        return key in self.items

    def add(self, key, value):
        self.items[key] = value
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.items, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path)


class Decider:
    def __init__(self, params, registry, scope, clock=time.monotonic):
        self.p, self.registry, self.scope, self.clock = params, registry, scope, clock
        self.state, self.state_ts, self.status = None, None, None
        self.mission, self.last_found = {}, None
        self.arena = None
        self.episode = None

    # ---- entradas MQTT
    def on_status(self, value):
        self.status = value
        if value != "online" and self.episode and not self.episode.done:
            LOG.warning("rover offline: decisão em curso cancelada")
            self.episode = None

    def on_mission(self, value):
        tags = {row["id"]: row["status"] for row in value["tags"]}
        for tag, status in tags.items():
            if status == "ENCONTRADA" and self.mission.get(tag) != "ENCONTRADA":
                self.last_found = tag
        self.mission = tags
        ep = self.episode
        if ep and not ep.done and ep.tag is None and self.target_tag() is not None:
            ep.tag = self.target_tag()
            ep.key = f"{self.scope}|{self.round_key()}|tag{ep.tag}"
            if ep.key in self.registry:
                LOG.info("artefato %s já publicado: não repete", ep.key)
                ep.done = True

    def on_arena(self, arena):
        self.arena = arena

    def on_state(self, value):
        state, ts = value["state"], value["ts"]
        previous, self.state, self.state_ts = self.state, state, ts
        if state not in COLLECTING:
            if self.episode and not self.episode.done:
                LOG.info("estado %s: artefato sem decisão, nada publicado", state)
            self.episode = None
            return
        if self.episode is None:      # ARTEFATO_ENCONTRADO -> COLETA continua o mesmo episódio
            self.start()

    def target_tag(self):
        found = [t for t, s in self.mission.items() if s == "ENCONTRADA"]
        if self.last_found in found:
            return self.last_found
        return found[-1] if found else None

    def round_key(self):
        return f"rodada{self.arena.round_id}" if self.arena else "sem-rodada"

    def start(self):
        if self.status != "online":
            LOG.warning("estado %s com rover não online: ignorado", self.state)
            return
        tag = self.target_tag()
        key = f"{self.scope}|{self.round_key()}|" + (f"tag{tag}" if tag is not None else f"ts{self.state_ts}")
        if self.arena and tag is not None and any(m.tag == tag and m.removed for m in self.arena.manifest):
            LOG.warning("tag %s removida da rodada pelo juiz: não publica", tag)
            self.episode = Episode(key, tag, self.clock(), done=True)
            return
        if key in self.registry:
            LOG.info("artefato %s já publicado (%s): não repete", key, self.registry.items[key].get("artifact"))
            self.episode = Episode(key, tag, self.clock(), done=True)
            return
        LOG.info("ARTEFATO_ENCONTRADO: classificando (tag=%s, chave=%s)", tag, key)
        self.episode = Episode(key, tag, self.clock())

    # ---- entrada de visão
    def observe(self, t_frame, dets, tags):
        ep = self.episode
        if ep is None or ep.done or t_frame < ep.started:
            return None
        p = self.p
        target, tag_in_image = pick_target(dets, tags, ep.tag, p["conf_quadro_min"])
        if target is None:
            ep.samples.append((t_frame, None, False, None, 0., False))
        else:
            vote = (target.artifact if target.publishable else
                    "rocha" if target.rock else "?" + family(target.label))
            ep.samples.append((t_frame, vote, target.publishable, target.artifact, target.conf, tag_in_image,
                               target.label))
        ep.samples = [s for s in ep.samples if s[0] >= t_frame - p["janela_s"]]
        if t_frame - ep.started < p["janela_s"]:
            return None
        voted = [s for s in ep.samples if s[1] is not None]
        if t_frame - ep.started > p["espera_max_s"] and "lento" not in ep.warned:
            ep.warned.add("lento")
            LOG.warning("%.0f s sem decisão confiável para %s (nada publicado)", p["espera_max_s"], ep.key)
        if len(voted) < p["min_quadros"]:
            return None
        counts = {}
        for s in voted:
            counts.setdefault(s[1], []).append(s)
        vote, rows = max(counts.items(), key=lambda kv: (len(kv[1]), sum(r[4] for r in kv[1])))
        share = len(rows) / len(voted)
        mean = sum(r[4] for r in rows) / len(rows)
        if share < p["consistencia_min"] or mean < p["conf_media_min"]:
            return None
        if not rows[0][2]:
            if vote not in ep.warned and vote == "rocha":
                ep.warned.add(vote)
                LOG.info("rocha estável diante do robô: não é artefato do contrato, nada publicado")
            elif vote not in ep.warned:
                ep.warned.add(vote)
                LOG.warning("objeto estável da família %s sem mapeamento confirmado: NÃO publicado "
                            "(edite config/yolo_classes.json)", vote[1:])
            return None
        ep.done = True
        labels = {}
        for r in rows:
            labels[r[6]] = labels.get(r[6], 0) + 1
        label = max(labels, key=labels.get)
        return Decision(ep.key, rows[0][3], round(mean, 3), ep.tag, len(rows), any(r[5] for r in rows), label)


# --------------------------------------------------------------------------- vídeo

class Grabber(threading.Thread):
    """Lê o RTSP continuamente e guarda só o quadro mais recente. Reconecta sozinho."""
    def __init__(self, url):
        super().__init__(daemon=True, name="rtsp")
        self.url, self.lock, self.stop = url, threading.Lock(), threading.Event()
        self.frame, self.t, self.seq = None, 0., 0
        self.connected, self.reconnects, self.fps = False, 0, 0.

    def run(self):
        import cv2
        delay = 1.
        while not self.stop.is_set():
            cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG, [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                                                              cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000])
            if not cap.isOpened():
                cap.release()
                if self.connected or delay == 1.:
                    LOG.warning("RTSP indisponível em %s, tentando de novo", self.url)
                self.connected = False
                self.stop.wait(delay)
                delay = min(2., delay * 2)
                continue
            if self.seq:
                self.reconnects += 1
            LOG.info("RTSP conectado: %s", self.url)
            self.connected, delay = True, 1.
            count, t0 = 0, time.monotonic()
            while not self.stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    LOG.warning("RTSP interrompido: reconectando")
                    break
                now = time.monotonic()
                with self.lock:
                    self.frame, self.t, self.seq = frame, now, self.seq + 1
                count += 1
                if now - t0 >= 2:
                    self.fps, count, t0 = count / (now - t0), 0, now
            cap.release()
            self.connected = False

    def latest(self):
        with self.lock:
            return self.frame, self.t, self.seq


# --------------------------------------------------------------------------- MQTT

class Link:
    """MQTT só de leitura de telemetria, mais a publicação de `detection` no modo oficial."""
    TOPICS = ("status", "state", "mission", "mode")

    def __init__(self, settings, official):
        from rover.mqtt import PahoClient
        filters = tuple((PREFIX + n, 1) for n in self.TOPICS) + ((ARENA_TOPIC, 1),)
        self.official = official
        self.client = PahoClient(settings, filters, prioritize_commands=False)

    def poll(self):
        online, _, packets = self.client.inbox.poll()
        return online, packets

    def publish(self, decision):
        value = {"artifact": decision.artifact, "conf": decision.conf}
        if decision.tag is not None:
            value["tag"] = decision.tag
        payload = encode_telemetry("detection", value)          # valida contra o contrato
        if not self.official:
            LOG.info("[TESTE] publicaria %sdetection %s", PREFIX, payload.decode())
            return True
        if not self.client.inbox.online:
            return False
        info = self.client.client.publish(PREFIX + "detection", payload, qos=1, retain=False)
        if info.rc:
            return False
        try:
            info.wait_for_publish(timeout=2.)
        except RuntimeError:
            pass
        LOG.info("[OFICIAL] publicado %sdetection %s (ack=%s)", PREFIX, payload.decode(), info.is_published())
        return True     # já entregue ao cliente: QoS 1 retransmite sozinho, nunca republicamos

    def close(self):
        self.client.close()


ORDER = {ARENA_TOPIC: 0, PREFIX + "status": 1, PREFIX + "mission": 2, PREFIX + "mode": 3, PREFIX + "state": 4}


def handle(decider, packets):
    # Dentro de um lote, contexto antes do estado (os retidos chegam com state antes de mission).
    for packet in sorted(packets, key=lambda p: ORDER.get(p.topic, 5)):
        try:
            if packet.topic == ARENA_TOPIC:
                decider.on_arena(Arena.decode(packet.payload))
                continue
            name = packet.topic.removeprefix(PREFIX)
            value = decode_telemetry(name, packet.payload)
            if name == "status":
                decider.on_status(value)
            elif name == "mission":
                decider.on_mission(value)
            elif name == "state":
                decider.on_state(value)
        except (ValueError, TypeError, KeyError, OverflowError, UnicodeDecodeError) as error:
            LOG.warning("payload inválido em %s ignorado (%s)", packet.topic, error)


# --------------------------------------------------------------------------- saída visual

def annotate(frame, dets, tags, info):
    import cv2
    out = frame.copy()
    for d in dets:
        color = ((0, 200, 0) if d.publishable else (40, 90, 160) if d.rock else
                 (0, 200, 255) if d.artifact else (160, 160, 160))
        x1, y1, x2, y2 = map(int, d.box)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        name = (d.artifact if d.publishable else "rocha" if d.rock else
                f"{d.artifact}?" if d.artifact else "nao mapeado")
        text = f"{d.label} -> {name} {d.conf:.2f}"
        cv2.putText(out, text, (x1, max(14, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, .45, (0, 0, 0), 3)
        cv2.putText(out, text, (x1, max(14, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, .45, color, 1)
    for t in tags:
        cx, cy = map(int, t.center)
        cv2.drawMarker(out, (cx, cy), (255, 0, 255), cv2.MARKER_CROSS, 18, 2)
        cv2.putText(out, f"tag {t.id}", (cx + 8, cy - 8), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 0, 255), 2)
    for i, line in enumerate(info):
        cv2.putText(out, line, (6, 18 + 18*i), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 0, 0), 3)
        cv2.putText(out, line, (6, 18 + 18*i), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1)
    return out


class Preview:
    """MJPEG anotado em http://127.0.0.1:PORTA/ (funciona sem janela)."""
    def __init__(self, port):
        self.lock, self.jpeg, self.status, self.seq = threading.Lock(), None, {}, 0
        preview = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_GET(self):
                if self.path == "/":
                    body = (b"<!doctype html><title>YOLO rover03</title><body style='margin:0;background:#111'>"
                            b"<img src='/stream.mjpg' style='width:100%;max-width:960px'></body>")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/status.json":
                    with preview.lock:
                        body = json.dumps(preview.status).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/stream.mjpg":
                    self.send_response(200)
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                    self.end_headers()
                    last = -1
                    try:
                        while True:
                            with preview.lock:
                                seq, jpeg = preview.seq, preview.jpeg
                            if jpeg and seq != last:
                                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                                 + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                                last = seq
                            time.sleep(.03)
                    except OSError:
                        pass
                else:
                    self.send_error(404)

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True, name="preview").start()

    def update(self, image, status):
        import cv2
        ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 75])
        with self.lock:
            self.status = status
            if ok:
                self.jpeg, self.seq = jpeg.tobytes(), self.seq + 1


# --------------------------------------------------------------------------- principal

def broker_settings(args):
    from rover.config import mqtt_settings
    host = os.getenv("MQTT_HOST", "").strip()
    local = host in ("127.0.0.1", "localhost", "::1")
    return mqtt_settings(allow_anonymous=local)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modo", choices=("teste", "oficial"), default="teste",
                    help="teste (padrão) nunca publica; oficial publica uma detection por artefato")
    ap.add_argument("--rtsp", default=os.getenv("YOLO_RTSP", "rtsp://127.0.0.1:8555/pov"),
                    help="endereço RTSP do MediaMTX local (ou arquivo de vídeo para ensaio)")
    ap.add_argument("--modelo", default=os.getenv("YOLO_MODEL", str(DEFAULT_MODEL)))
    ap.add_argument("--mapa", default=str(DEFAULT_MAP), help="JSON de mapeamento classe -> artefato")
    ap.add_argument("--conf", type=float, default=None,
                    help="confiança mínima por quadro (padrão: conf_quadro_min do mapa)")
    ap.add_argument("--device", default="auto", help="auto, mps ou cpu")
    ap.add_argument("--sem-esticar", action="store_true",
                    help="não esticar 640x480 para 640x640 (o treino usou esticamento)")
    ap.add_argument("--sem-apriltag", action="store_true")
    ap.add_argument("--sem-mqtt", action="store_true", help="só vídeo e inferência")
    ap.add_argument("--janela", action="store_true", help="abre janela OpenCV (além do MJPEG)")
    ap.add_argument("--preview-port", type=int, default=8095, help="0 desliga o MJPEG local")
    ap.add_argument("--registro", default=str(DEFAULT_REGISTRY),
                    help="arquivo dos artefatos já publicados (modo oficial)")
    ap.add_argument("--esquecer", action="store_true",
                    help="apaga o registro de publicados antes de iniciar (nova rodada de bancada)")
    ap.add_argument("--max-segundos", type=float, default=0, help="encerra depois de N s (ensaios)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    official = args.modo == "oficial"
    if official and args.sem_mqtt:
        ap.error("--modo oficial exige MQTT")
    mapping = Mapping.load(args.mapa)
    params = dict(mapping.params)
    if args.conf is not None:
        params["conf_quadro_min"] = args.conf
    analyzer = Analyzer(args.modelo, mapping, args.device, conf=min(.25, params["conf_quadro_min"]),
                        stretch=not args.sem_esticar, apriltag=not args.sem_apriltag)
    Mapping.load(args.mapa, list(analyzer.names.values()))      # confere nomes contra o modelo
    analyzer.warmup()
    ok, pending = mapping.summary()
    LOG.info("modelo %s (%d classes) em %s; publicáveis: %s; rochas (nunca publicadas): %d; "
             "%d classes pendentes de confirmação", Path(args.modelo).name, len(analyzer.names),
             analyzer.device, ok or "nenhum", len(mapping.rocks), len(pending))

    link, scope = None, "local"
    if not args.sem_mqtt:
        settings = broker_settings(args)
        scope = f"{settings[0]}:{settings[1]}"
        link = Link(settings, official)
        LOG.info("MQTT %s (usuário %s, senha %s) — modo %s", scope, TEAM,
                 "definida" if settings[3] else "ausente", args.modo.upper())
    if official:
        LOG.warning("MODO OFICIAL: cada artefato gera no máximo UMA publicação em %sdetection", PREFIX)
    if args.esquecer and Path(args.registro).exists():
        Path(args.registro).unlink()
        LOG.info("registro de publicados apagado")
    registry = Registry(args.registro if official else None)
    decider = Decider(params, registry, scope)

    grabber = Grabber(args.rtsp)
    grabber.start()
    preview = Preview(args.preview_port) if args.preview_port else None
    if preview:
        LOG.info("pré-visualização anotada: http://127.0.0.1:%d/", args.preview_port)
    window = args.janela
    if window:
        import cv2
    last_seq, frames, t_rate, rate, latencies = 0, 0, time.monotonic(), 0., []
    t_log, started = time.monotonic(), time.monotonic()
    pending_decision, mqtt_online = None, False
    try:
        while True:
            if args.max_segundos and time.monotonic() - started > args.max_segundos:
                break
            if link:
                mqtt_online, packets = link.poll()
                handle(decider, packets)
            if pending_decision and link:
                if link.publish(pending_decision):
                    d = pending_decision
                    registry.add(d.key, {"artifact": d.artifact, "classe": d.label, "conf": d.conf, "tag": d.tag,
                                         "quadros": d.frames,
                                         "tag_na_imagem": d.tag_in_image, "hora": time.strftime("%H:%M:%S"),
                                         "modo": args.modo})
                    pending_decision = None
            frame, t_frame, seq = grabber.latest()
            if frame is None or seq == last_seq:
                if window:
                    cv2.waitKey(5)
                else:
                    time.sleep(.005)
                continue
            last_seq = seq
            dets = analyzer.detect(frame)
            tags = analyzer.apriltags(frame)
            done = time.monotonic()
            latencies = (latencies + [done - t_frame])[-30:]
            frames += 1
            if done - t_rate >= 1:
                rate, frames, t_rate = frames / (done - t_rate), 0, done
            decision = decider.observe(t_frame, dets, tags)
            if decision:
                LOG.info("decisão: %s (classe %s) conf=%.2f tag=%s (%d quadros, tag na imagem=%s)",
                         decision.artifact, decision.label, decision.conf, decision.tag, decision.frames,
                         decision.tag_in_image)
                pending_decision = decision
            latency_ms = 1000 * sum(latencies) / len(latencies)
            ep = decider.episode
            info = [f"{args.modo.upper()} | {analyzer.device} | {rate:.1f} fps | {latency_ms:.0f} ms",
                    f"MQTT {'ok' if mqtt_online else '--'} | estado {decider.state or '-'} | tag alvo "
                    f"{ep.tag if ep else '-'} | {'publicado' if ep and ep.done else 'decidindo' if ep else ''}"]
            if preview or window:
                image = annotate(frame, dets, tags, info)
                if preview:
                    preview.update(image, {"modo": args.modo, "fps": round(rate, 1), "latencia_ms": round(latency_ms),
                                           "rtsp": grabber.connected, "reconexoes": grabber.reconnects,
                                           "mqtt": mqtt_online, "estado": decider.state,
                                           "deteccoes": [[d.label, round(d.conf, 2), "rocha" if d.rock else d.artifact,
                                                          d.publishable]
                                                         for d in dets],
                                           "tags": [t.id for t in tags]})
                if window:
                    cv2.imshow("YOLO rover03", image)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
            if done - t_log >= 10:
                t_log = done
                LOG.info("vídeo %.1f fps | inferência %.1f fps | latência %.0f ms | reconexões %d | estado %s",
                         grabber.fps, rate, latency_ms, grabber.reconnects, decider.state)
    except KeyboardInterrupt:
        pass
    finally:
        grabber.stop.set()
        if link:
            link.close()
        LOG.info("encerrado")


if __name__ == "__main__":
    main()
