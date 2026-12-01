"""Ground station local. A interface usa as mesmas mensagens MQTT da competição."""
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from threading import Lock
import time
from urllib.parse import urlsplit

from rover.config import ARTIFACTS, TEAM, integer, number
from rover.contract import ARENA_TOPIC, MODES, PREFIX, STATES, Arena, command, epoch_ms, object_json
from rover.mqtt import publish_command


def gamepad_settings(raw):
    config = {"index": 0, "deadman_button": 4, "linear_axis": 1, "angular_axis": 0,
              "invert_linear": True, "invert_angular": True, "dead_zone": .15} | raw
    for key in ("index", "deadman_button", "linear_axis", "angular_axis"):
        integer(config[key], 0, 31)
    for key in ("invert_linear", "invert_angular"):
        if type(config[key]) is not bool:
            raise ValueError("inversão do gamepad inválida")
    number(config["dead_zone"], .01, .5)
    return config


class Station:
    def __init__(self, bus, settings, sim=None, video=None):
        self.bus, self.sim, self.video = bus, sim, video
        self.arena = None
        self.arena_url = settings.get("arena_url")
        self.arena_kind = settings.get("arena_kind", "image")
        if self.arena_url:
            address = urlsplit(self.arena_url)
            if address.scheme not in ("http", "https") or not address.hostname or address.username or address.password:
                raise ValueError("arena_url inválida ou contém credenciais")
        if self.arena_kind not in ("image", "frame"):
            raise ValueError("arena_kind deve ser image ou frame")
        self.gamepad = gamepad_settings(settings.get("gamepad", {}))
        self.state = {"status": "offline", "state": "IDLE", "mode": "MANUAL", "detection": [],
                      "battery": None, "mission": None}
        self.lock = Lock()
        self.command_lock = Lock()
        self.drive_sequences = {}
        self.connected = False
        self.generation = None
        self.token = token_urlsafe(24)

    def step(self):
        online, _, packets = self.bus.inbox.poll() if self.bus else (False, None, ())
        with self.lock:
            self.connected = online
            for packet in packets:
                try:
                    if packet.topic == ARENA_TOPIC:
                        next_arena = Arena.decode(packet.payload)
                        if self.arena is None or next_arena.ts >= self.arena.ts or next_arena.round_id != self.arena.round_id:
                            if self.arena is None or next_arena.round_id != self.arena.round_id:
                                self.state["detection"] = []
                            self.arena = next_arena
                        continue
                    name = packet.topic.removeprefix(PREFIX)
                    if name not in self.state:
                        continue
                    if name in ("status", "state", "mode"):
                        value = packet.payload.decode("ascii")
                        options = {"status": ("online", "offline"), "state": STATES, "mode": MODES}
                        if value not in options[name]:
                            continue
                    else:
                        value = object_json(packet.payload)
                    if name == "detection":
                        if value["artifact"] not in ARTIFACTS:
                            continue
                        number(value["conf"], 0, 1)
                        integer(value["ts"], 0, 2**53)
                        if "tag" in value:
                            integer(value["tag"], 0, 1_000_000)
                        self.state["detection"] = [value, *self.state["detection"]][:12]
                    else:
                        if name == "battery":
                            integer(value["ts"], 0, 2**53)
                            number(value["v"], 0, 100)
                            number(value["pct"], 0, 100)
                            number(value["i"], -1000, 1000)
                        if name == "mission" and (not isinstance(value["tags"], dict)
                            or any(state not in ("ENCONTRADA", "COLETADA") for state in value["tags"].values())):
                            continue
                        self.state[name] = value
                except (ValueError, TypeError, KeyError, OverflowError):
                    continue
        if self.video:
            self.video.step()

    def snapshot(self):
        with self.lock:
            state = self.state.copy()
            state["connected"] = self.connected
            if not self.connected:
                state["status"] = "offline"
            state["arena"] = None
            if self.arena:
                state["arena"] = asdict(self.arena) | {"current_ms": self.arena.elapsed(epoch_ms())}
        state["team"] = TEAM
        state["video_only"] = self.bus is None
        state["gamepad"] = self.gamepad
        state["simulation"] = bool(self.sim)
        state["local"] = self.sim.snapshot if self.sim else None
        state["video"] = self.video.status() if self.video else {
            "pov": "/pov.png" if self.sim else None, "whip": "Desativada", "enabled": False, "local": bool(self.sim)}
        state["video"]["arena_url"] = self.arena_url or ("/arena.png" if self.sim else None)
        state["video"]["arena_kind"] = self.arena_kind
        return state

    def control(self, data):
        if self.bus is None:
            raise ValueError("controle indisponível no modo de teste de vídeo")
        domain, name = data.get("domain", "mqtt"), data["name"]
        if domain == "video":
            if not self.video or name != "whip" or type(data["enabled"]) is not bool:
                raise ValueError("retransmissão indisponível")
            self.video.toggle(data["enabled"])
            return
        if domain == "simulation":
            if not self.sim or name not in ("rearm", "capture", "safe"):
                raise ValueError("ação simulada indisponível")
            self.sim.events.put(name)
            return
        if domain != "mqtt":
            raise ValueError("comando desconhecido")
        payload = data.get("payload", {})
        if not isinstance(payload, dict):
            raise ValueError("parâmetros inválidos")
        now_ms = epoch_ms()
        timestamp = data.get("issued_ms", now_ms)
        if name == "vel" and not -100 <= now_ms - integer(timestamp, 0, 2**53) <= 250:
            raise ValueError("teleoperação expirou na ground station")
        payload = payload | {"ts": timestamp if name == "vel" else now_ms}
        command(name, json.dumps(payload).encode(), now_ms)
        with self.command_lock:
            if name == "vel":
                source, seq = data.get("source"), data.get("seq")
                if not isinstance(source, str) or len(source) > 40 or type(seq) is not int or seq < 0:
                    raise ValueError("sequência de teleop inválida")
                if seq <= self.drive_sequences.get(source, -1):
                    return
                if len(self.drive_sequences) >= 16 and source not in self.drive_sequences:
                    self.drive_sequences.pop(next(iter(self.drive_sequences)))
                self.drive_sequences[source] = seq
            if not publish_command(self.bus, name, payload):
                raise OSError("MQTT indisponível")


ASSETS = Path(__file__).with_name("ui")


def web_server(station, port):
    integer(port, 0, 65535)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def reply(self, code, body, content_type):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def host_valid(self):
            return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",
                                                f"localhost:{self.server.server_port}")

        def do_GET(self):
            assets = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript"),
                      "/style.css": ("style.css", "text/css")}
            if not self.host_valid():
                self.reply(403, b"", "text/plain")
            elif self.path in assets:
                filename, kind = assets[self.path]
                body = (ASSETS / filename).read_bytes()
                if self.path == "/":
                    body = body.replace(b"__CONTROL_TOKEN__", station.token.encode())
                self.reply(200, body, kind)
            elif self.path == "/api/status":
                self.reply(200, json.dumps(station.snapshot(), allow_nan=False).encode(), "application/json")
            elif self.path.split("?")[0] in ("/pov.png", "/arena.png") and station.sim:
                self.reply(200, station.sim.scene.frame(self.path.startswith("/arena")), "image/png")
            else:
                self.reply(404, b"", "text/plain")

        def do_POST(self):
            origin = self.headers.get("Origin")
            if (self.path != "/api/control" or not self.host_valid()
                or (origin and origin != "http://" + self.headers["Host"])
                or not compare_digest(self.headers.get("X-Rover-Control", "").encode(), station.token.encode())):
                self.reply(403, b"", "text/plain")
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 2048 or self.headers.get_content_type() != "application/json":
                    raise ValueError("requisição inválida")
                station.control(object_json(self.rfile.read(size)))
                self.reply(200, b'{"ok":true}', "application/json")
            except (KeyError, ValueError, TypeError, OverflowError):
                self.reply(400, b'{"error":"Comando ou configuracao invalida"}', "application/json")
            except OSError:
                self.reply(503, b'{"error":"Servico indisponivel"}', "application/json")

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def camera_server(worker, port=8081):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_GET(self):
            if self.path != "/camera.mjpg":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()
            latest = -1
            try:
                self.connection.settimeout(3)
                while not worker.stop.is_set():
                    with worker.lock:
                        timestamp, frame = worker.view.timestamp, worker.jpeg
                    if frame and timestamp > latest and time.monotonic() - timestamp < 2:
                        header = f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(frame)}\r\n\r\n"
                        self.wfile.write(header.encode() + frame + b"\r\n")
                        latest = timestamp
                    worker.stop.wait(.02)
            except OSError:
                pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
