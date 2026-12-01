"""Integrações de loopback opcionais. Nenhum teste conecta ao servidor oficial."""
import asyncio
from contextlib import contextmanager
from http.client import HTTPConnection
import importlib.util
import json
import logging
import os
from pathlib import Path
from secrets import token_urlsafe
import socket
import subprocess
import tempfile
from threading import Event, Thread
import time
from unittest import TestCase, skipUnless
from unittest.mock import patch
from urllib.request import urlopen

from rover.__main__ import run_simulation, run_station
from rover.config import TEAM, mqtt_settings
from rover.contract import ARENA_TOPIC, PREFIX, decode_telemetry, epoch_ms
from rover.mqtt import PahoClient, agent_bus, publish_sim_arena, publish_telemetry, station_bus
from rover.scenarios import round_packet
from rover.station import Station
from rover.video import VideoStation, binary, camera_command, stop_process, udp_url
from rover.wire import Frame, SerialTransport

RUN = os.environ.get("ROVER_INTEGRATION") == "1"
LOG = logging.getLogger("rover")


def free_port(proto=socket.SOCK_STREAM):
    with socket.socket(type=proto) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def until(predicate, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.04)
    raise AssertionError("timeout aguardando integração de loopback")


def http_json(port, path):
    try:
        with urlopen(f"http://127.0.0.1:{port}{path}", timeout=.4) as response:
            return json.load(response)
    except OSError:
        return None


@skipUnless(RUN, "ative ROVER_INTEGRATION=1 para loopback")
class LoopbackTests(TestCase):
    def test_video_only_station_without_mqtt(self):
        from types import SimpleNamespace

        try:
            binary("mediamtx")
            binary("ffmpeg")
        except ValueError as error:
            self.skipTest(str(error))
        ports = {name: free_port() for name in ("http_port", "rtsp_port", "webrtc_port", "api_port")}
        ports.update({name: free_port(socket.SOCK_DGRAM) for name in ("ice_port", "udp_port")})
        port = ports.pop("http_port")
        arena_url = "http://arena.test:8080/arena.html"
        config = {"http_port": port, "arena_url": arena_url, "arena_kind": "frame",
                  "video": ports | {"listen_ip": "127.0.0.1"}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "station.json")
            path.write_text(json.dumps(config))
            args = SimpleNamespace(config=path, port=None, video_only=True, video=False)
            stop = Event()
            program = Thread(target=run_station, args=(args, stop), daemon=True)
            encoder = None
            with patch("rover.__main__.mqtt_settings", side_effect=AssertionError("MQTT no teste de vídeo")):
                program.start()
                try:
                    initial = until(lambda: http_json(port, "/api/status"))
                    self.assertTrue(initial["video_only"])
                    self.assertFalse(initial["connected"])
                    self.assertEqual(initial["video"]["arena_url"], arena_url)
                    self.assertEqual(initial["video"]["arena_kind"], "frame")
                    encoder = subprocess.Popen(
                        camera_command("test", 20, 1000, udp_url("127.0.0.1", ports["udp_port"])),
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    ready = until(lambda: (status := http_json(port, "/api/status")) and
                                  status["video"]["local"] and status)
                    with urlopen(ready["video"]["pov"], timeout=2) as response:
                        self.assertEqual(response.status, 200)
                finally:
                    stop_process(encoder)
                    stop.set()
                    program.join(timeout=4)

    def test_ground_station_http_and_control(self):
        from types import SimpleNamespace
        port = free_port()
        stop = Event()
        program = Thread(target=run_simulation, args=(SimpleNamespace(port=port, config=None), stop), daemon=True)
        program.start()

        def status():
            return http_json(port, "/api/status")

        try:
            self.assertEqual(until(lambda: status() and status()["status"] == "online" and status())["state"], "IDLE")
            with urlopen(f"http://127.0.0.1:{port}/", timeout=1) as response:
                import re
                page = response.read().decode()
                token = re.search(r'<meta name="rover-control" content="([^"]+)">', page)[1]
                self.assertIn("Ground station", page)
            with urlopen(f"http://127.0.0.1:{port}/pov.png", timeout=1) as response:
                self.assertEqual(response.read(8), b"\x89PNG\r\n\x1a\n")

            def control(name, *, token_header=token, **data):
                conn = HTTPConnection("127.0.0.1", port, timeout=3)
                try:
                    conn.request("POST", "/api/control", json.dumps({"name": name, **data}),
                                 {"Content-Type": "application/json", "X-Rover-Control": token_header})
                    return conn.getresponse().status
                finally:
                    conn.close()

            self.assertEqual(control("rearm", token_header="", domain="simulation"), 403)
            self.assertEqual(control("rearm", domain="simulation"), 200)
            until(lambda: status()["local"]["armed"])
            self.assertEqual(control("mode", payload={"mode": "AUTONOMO"}), 200)
            until(lambda: status()["mode"] == "AUTONOMO")
            self.assertEqual(control("stop"), 200)
            until(lambda: not status()["local"]["armed"])
            self.assertEqual(status()["mode"], "MANUAL")
        finally:
            stop.set()
            program.join(timeout=3)

    @skipUnless(importlib.util.find_spec("serial") and os.name == "posix", "pySerial/PTY indisponível")
    def test_serial_pty_confirm_timeout_reconnect(self):
        import pty
        import select
        master, slave = pty.openpty()
        transport = SerialTransport({"port": os.ttyname(slave), "baud": 115200, "timeout_s": .06})
        done, mute = Event(), Event()

        def peer():
            buffer = b""
            while not done.is_set():
                if select.select([master], [], [], .02)[0]:
                    chunk = os.read(master, 1024)
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        try:
                            frame = Frame.decode(line + b"\n")
                        except ValueError:
                            continue
                        if not mute.is_set():
                            os.write(master, b"invalid\n" + Frame(frame.session, frame.seq, "ACK").encode())

        worker = Thread(target=peer, daemon=True)
        worker.start()
        try:
            self.assertEqual(transport.request(Frame(0, 1, "GET_STATUS"), 0).seq, 1)
            mute.set()
            with self.assertRaises(OSError):
                transport.request(Frame(0, 2, "GET_STATUS"), 0)
            self.assertIsNone(transport.port)
            mute.clear()
            self.assertEqual(transport.request(Frame(0, 3, "GET_STATUS"), 0).seq, 3)
        finally:
            done.set()
            worker.join(timeout=1)
            transport.close()
            os.close(master)
            os.close(slave)

    @skipUnless(importlib.util.find_spec("amqtt") and importlib.util.find_spec("paho"),
                "instale requirements-test.txt")
    def test_mqtt_tcp_ws_auth_last_will_and_reconnection(self):
        from amqtt.broker import Broker
        from pwdlib import PasswordHash

        tcp, ws = free_port(), free_port()
        password = token_urlsafe(16)
        with tempfile.TemporaryDirectory() as directory:
            credential = Path(directory, "users")
            credential.write_text(TEAM + ":" + PasswordHash.recommended().hash(password) + "\n")
            credential.chmod(0o600)
            config = {
                "listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{tcp}"},
                              "websocket": {"type": "ws", "bind": f"127.0.0.1:{ws}"}},
                "plugins": {"amqtt.plugins.authentication.FileAuthPlugin": {"password_file": str(credential)}},
                "session_expiry_interval": 5
            }
            leave, started = Event(), Event()
            errors = []

            async def loop():
                broker = Broker(config)
                await broker.start()
                started.set()
                while not leave.is_set():
                    await asyncio.sleep(.035)
                await broker.shutdown()

            def hosting():
                try:
                    asyncio.run(loop())
                except Exception as error:
                    errors.append(error)
                    started.set()

            def start_broker():
                leave.clear()
                started.clear()
                service = Thread(target=hosting, daemon=True)
                service.start()
                self.assertTrue(started.wait(5))
                self.assertFalse(errors, errors)
                return service

            thread = start_broker()
            client = station = denied = observer = None
            try:
                with patch.dict(os.environ, MQTT_HOST="127.0.0.1", MQTT_PORT=str(tcp),
                                MQTT_TRANSPORT="tcp", MQTT_PASSWORD=password):
                    cfg = mqtt_settings()
                    self.assertEqual(cfg[:3], ("127.0.0.1", tcp, "tcp"))
                client = agent_bus(lambda filters, will: PahoClient(cfg, filters, will))
                station = station_bus(lambda filters: PahoClient(("127.0.0.1", ws, "websockets", password), filters))
                denied = station_bus(lambda filters: PahoClient(("127.0.0.1", tcp, "tcp", token_urlsafe(8)), filters))
                until(lambda: client.inbox.online and station.inbox.online)
                self.assertFalse(denied.inbox.online)
                denied.close()
                denied = None
                self.assertTrue(publish_telemetry(client, "status", "online", wait=True))
                ts = epoch_ms()
                telemetry = {"state": "BUSCA", "mode": "MANUAL", "mission": {"tags": []},
                             "battery": {"v": 7.82, "pct": 71.0, "i": 1.3},
                             "detection": {"artifact": "cilindro", "conf": .87}}
                for name, value in telemetry.items():
                    self.assertTrue(publish_telemetry(client, name, value, wait=True, clock=lambda: ts))
                live = {}

                def received_telemetry():
                    for packet in station.inbox.poll()[2]:
                        live[packet.topic] = packet
                    return all(PREFIX + name in live for name in telemetry)

                until(received_telemetry)
                for name, qos in (("battery", 0), ("detection", 1)):
                    packet = live[PREFIX + name]
                    self.assertEqual((packet.qos, packet.retain), (qos, False))
                    self.assertEqual(decode_telemetry(name, packet.payload), {"ts": ts, **telemetry[name]})
                ground_station = Station(station, {})
                commands = {
                    "vel": ({"linear": .25, "angular": 0}, 0),
                    "mode": ({"mode": "AUTONOMO"}, 1),
                    "arm_joint": ({"joint": "pa", "angle": 45}, 1),
                    "arm_preset": ({"preset": "READY"}, 1),
                    "gripper": ({"action": "open"}, 1),
                    "stop": ({}, 1),
                }
                with patch.object(station.client, "publish", wraps=station.client.publish) as publish:
                    for name, (payload, _) in commands.items():
                        ground_station.control({"name": name, "payload": payload, "source": "loopback", "seq": 1})
                # O aMQTT usa o QoS da assinatura ao encaminhar comandos ao agente.
                self.assertEqual([(call.args[0], call.kwargs["qos"], call.kwargs["retain"]) for call in publish.call_args_list],
                                 [(PREFIX + "cmd/" + name, qos, False) for name, (_, qos) in commands.items()])
                self.assertTrue(publish_sim_arena(station, round_packet(epoch_ms()), wait=True))
                captured = {}

                def received_commands():
                    captured.update((packet.topic, packet) for packet in client.inbox.poll()[2])
                    return ARENA_TOPIC in captured and all(PREFIX + "cmd/" + name in captured for name in commands)

                until(received_commands)
                for name, (payload, _) in commands.items():
                    packet = captured[PREFIX + "cmd/" + name]
                    self.assertFalse(packet.retain)
                    received = json.loads(packet.payload)
                    self.assertIs(type(received.pop("ts")), int)
                    self.assertEqual(received, payload)
                client.close_abrupt()

                def received_will():
                    return next((p for p in station.inbox.poll()[2]
                                 if p.topic == PREFIX + "status" and p.payload == b"offline"), None)

                self.assertEqual(until(received_will).qos, 1)

                observer = station_bus(lambda filters: PahoClient(cfg, filters))
                expected = {"status": "offline", "state": {"ts": ts, "state": "BUSCA"},
                            "mode": {"ts": ts, "mode": "MANUAL"}, "mission": {"ts": ts, "tags": []}}
                replayed = {}

                def after_subscribe():
                    for packet in observer.inbox.poll()[2]:
                        replayed[packet.topic] = packet
                    return all(PREFIX + name in replayed for name in expected) and ARENA_TOPIC in replayed

                until(after_subscribe)
                for name, value in expected.items():
                    packet = replayed[PREFIX + name]
                    self.assertEqual((packet.qos, packet.retain), (1, True))
                    self.assertEqual(decode_telemetry(name, packet.payload), value)
                self.assertTrue(replayed[ARENA_TOPIC].retain)
                self.assertFalse({PREFIX + "battery", PREFIX + "detection"} & replayed.keys())
                observer.close()
                observer = None
                leave.set()
                thread.join(timeout=6)
                self.assertFalse(thread.is_alive())
                until(lambda: not station.inbox.online)
                generation = station.inbox.generation
                thread = start_broker()
                until(lambda: station.inbox.online and station.inbox.generation > generation)
            finally:
                if observer:
                    observer.close()
                if denied:
                    denied.close()
                if client:
                    client.close()
                if station:
                    station.close()
                leave.set()
                thread.join(timeout=6)

    def test_mediamtx_whip_basic_and_independent_local_preview(self):
        try:
            mediamtx = binary("mediamtx")
            binary("ffmpeg")
        except ValueError as error:
            self.skipTest(str(error))
        ports = {name: free_port() for name in ("rtsp_port", "webrtc_port", "api_port")}
        ports.update({name: free_port(socket.SOCK_DGRAM) for name in ("ice_port", "udp_port")})
        video = VideoStation(ports | {"listen_ip": "127.0.0.1", "expected_pi_ip": "127.0.0.1"})
        judge_http, judge_ice, judge_api = free_port(), free_port(socket.SOCK_DGRAM), free_port()
        password = token_urlsafe(16)
        remote = encoder = None
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory, "judge.yml")
            config.write_text(json.dumps({
                "logLevel": "warn", "rtsp": False, "hls": False, "rtmp": False, "srt": False, "moq": False,
                "webrtcAddress": f"127.0.0.1:{judge_http}", "webrtcLocalUDPAddress": f"127.0.0.1:{judge_ice}",
                "webrtcIPsFromInterfaces": False, "webrtcAdditionalHosts": ["127.0.0.1"],
                "api": True, "apiAddress": f"127.0.0.1:{judge_api}",
                "authInternalUsers": [
                    {"user": TEAM, "pass": password, "permissions": [{"action":"publish", "path":f"rover/{TEAM}"}]},
                    {"user": "any", "ips": ["127.0.0.1/32"], "permissions": [{"action":"api"}, {"action":"read"}]}
                ],
                "paths": {f"rover/{TEAM}": {}}
            }))
            config.chmod(0o600)
            try:
                remote = subprocess.Popen([mediamtx, config], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                video.step()
                encoder = subprocess.Popen(camera_command("test", 20, 1000, udp_url("127.0.0.1", ports["udp_port"])),
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                until(lambda: video.status()["local"])
                with urlopen(video.preview, timeout=3) as response:
                    self.assertEqual(response.status, 200)
                with patch.dict(os.environ, WHIP_HOST=f"127.0.0.1:{judge_http}", WHIP_AUTH="basic", WHIP_PASSWORD=password):
                    video.toggle(True)
                video.step()

                def remote_media():
                    video.step()
                    p = http_json(judge_api, f"/v3/paths/get/rover/{TEAM}")
                    return p and p.get("ready") and p.get("inboundBytes", p.get("bytesReceived", 0)) > 0

                until(remote_media, 24)
                until(lambda: video.status()["whip"] == "WebRTC conectado")
                stop_process(remote)
                self.assertTrue(video.status()["local"])
                remote = subprocess.Popen([mediamtx, config], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                until(remote_media, 55)
                video.toggle(False)
                self.assertTrue(video.status()["local"])
                self.assertFalse(video.status()["enabled"])
            finally:
                stop_process(encoder)
                video.close()
                stop_process(remote)
