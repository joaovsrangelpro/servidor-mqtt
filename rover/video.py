"""Codificação no Pi e retransmissão por MediaMTX na ground station."""
from base64 import b64encode
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import logging
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Lock, Thread
import time
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

from rover.config import TEAM, integer

LOG = logging.getLogger(__name__)
WHIP_PATH = f"/rover/{TEAM}/whip"


def binary(name):
    candidate = os.getenv(name.upper() + "_BIN") or shutil.which(name)
    if not candidate and name == "ffmpeg":
        try:
            from imageio_ffmpeg import get_ffmpeg_exe
            candidate = get_ffmpeg_exe()
        except ImportError:
            pass
    if not candidate:
        raise ValueError(f"executável {name} indisponível")
    return candidate


def encoder_args(fps, kbps):
    integer(fps, 1, 30)
    integer(kbps, 100, 1500)
    # Keep VBV headroom for the full GOP, including the IDR and headers.
    target = min(kbps, 1350)
    return ["-vf", f"scale=640:480,fps={fps}", "-pix_fmt", "yuv420p", "-c:v", "libx264",
            "-profile:v", "baseline", "-preset", "ultrafast", "-tune", "zerolatency", "-threads", "1",
            "-b:v", f"{target}k", "-maxrate", f"{target}k", "-bufsize", f"{target//10}k",
            "-g", str(fps), "-keyint_min", str(fps), "-bf", "0", "-sc_threshold", "0",
            "-x264-params", "slices=1:repeat-headers=1:sliced-threads=0"]


def udp_url(host, port):
    ip = ipaddress.ip_address(host)
    return f"udp://{'[' + host + ']' if ip.version == 6 else host}:{integer(port, 1, 65535)}?pkt_size=1316"


def camera_command(source, fps, kbps, destination, camera_index=0):
    encoder = encoder_args(fps, kbps)
    cmd = [binary("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "warning"]
    if source == "test":
        cmd += ["-re", "-f", "lavfi", "-i", f"testsrc2=size=640x480:rate={fps}"]
    elif source == "rpicam":
        cmd += ["-framerate", str(fps), "-f", "h264", "-i", "pipe:0"]
        encoder = ["-c:v", "copy"]
    elif source == "mac-camera":
        device = integer(camera_index, 0, 63)
        cmd += ["-f", "avfoundation", "-framerate", "30", "-pixel_format", "nv12", "-i", f"{device}:none"]
    else:
        if source != "agent":
            raise ValueError("fonte de vídeo inválida")
        cmd += ["-rw_timeout", "3000000", "-use_wallclock_as_timestamps", "1",
                "-i", "http://127.0.0.1:8081/camera.mjpg"]
    return cmd + ["-map", "0:v:0", "-an", *encoder, "-muxdelay", "0", "-muxpreload", "0",
                  "-flush_packets", "1", "-f", "mpegts", destination]


def rpicam_args(fps, kbps, milliseconds):
    encoder_args(fps, kbps)
    return [binary("rpicam-vid"), "--nopreview", "--timeout", str(milliseconds), "--codec", "h264",
            "--profile", "baseline", "--width", "640", "--height", "480", "--framerate", str(fps),
            "--bitrate", str(kbps * 1000), "--intra", str(fps), "--inline", "--output", "-"]


def annex_b_types(data):
    import re
    starts = re.finditer(rb"\x00\x00(?:\x00)?\x01(.)", data, re.DOTALL)
    return [match[1][0] & 31 for match in starts]


def verify_h264(path, fps):
    """Inspeciona fluxo gravado, incluindo SPS, unidades NAL e cabeçalhos de fatia."""
    path = Path(path)
    ffmpeg = binary("ffmpeg")
    result = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "info", "-framerate", str(fps),
                             "-f", "h264", "-i", str(path), "-c:v", "copy", "-bsf:v", "trace_headers",
                             "-f", "null", "-"], capture_output=True, timeout=30, check=True, text=True)
    import re
    trace = result.stderr
    if not re.search(r"Video: h264 \((?:Constrained )?Baseline\).*640x480", trace):
        raise ValueError("fluxo sem Baseline 640×480")
    slice_types = [int(value) for value in re.findall(r"slice_type\s+\S+\s+=\s+(\d+)", trace)]
    first = [int(value) for value in re.findall(r"first_mb_in_slice\s+\S+\s+=\s+(\d+)", trace)]
    if not slice_types or any(item % 5 == 1 for item in slice_types) or not first or any(first):
        raise ValueError("B-frame ou múltiplas fatias")
    tick = re.search(r"num_units_in_tick\s+\S+\s+=\s+(\d+)", trace)
    scale = re.search(r"time_scale\s+\S+\s+=\s+(\d+)", trace)
    if not tick or not scale or not int(tick[1]) or abs(int(scale[1]) / (2 * int(tick[1])) - fps) > .1:
        raise ValueError("FPS indicado no SPS difere da configuração")
    frame = 0
    keys = []
    seen = set()
    for nal in annex_b_types(path.read_bytes()):
        if nal in (7, 8):
            seen.add(nal)
        elif nal in (1, 5):
            if nal == 5:
                if seen != {7, 8}:
                    raise ValueError("IDR sem SPS/PPS repetidos")
                keys.append(frame)
            seen.clear()
            frame += 1
    # Ignore a partial final GOP. GOP positions themselves must be exactly one second apart.
    if len(keys) < 2 or keys[0] != 0 or any(b-a != fps for a, b in zip(keys, keys[1:])):
        raise ValueError("GOP inválido")
    bitrate = round(path.stat().st_size * 8 * fps / frame / 1000)
    if bitrate > 1500:
        raise ValueError("bitrate H.264 excede 1500 kbps")
    return {"frames": frame, "keyframes": keys, "fps_configured": fps, "bitrate_kbps": bitrate,
            "baseline": True, "b_frames": 0, "slices_per_frame": 1}


def stop_process(process):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def subprocess_env():
    return {key: value for key, value in os.environ.items()
            if key not in ("MQTT_PASSWORD", "WHIP_PASSWORD")}


def send_video(source, fps, kbps, host, port, stop, camera_index=0):
    command = camera_command(source, fps, kbps, udp_url(host, port), camera_index)
    if source == "rpicam":
        with tempfile.TemporaryDirectory() as directory:
            sample = Path(directory, "rpicam.h264")
            with sample.open("wb") as output:
                subprocess.run(rpicam_args(fps, kbps, 3200), stdout=output, timeout=15,
                               check=True, env=subprocess_env())
            verify_h264(sample, fps)
    while not stop.is_set():
        camera = encoder = None
        try:
            if source == "rpicam":
                camera = subprocess.Popen(rpicam_args(fps, kbps, 0), stdout=subprocess.PIPE,
                                          env=subprocess_env())
            encoder = subprocess.Popen(command, stdin=camera.stdout if camera else None, env=subprocess_env())
            if camera:
                camera.stdout.close()
            LOG.info("event=video_sender_started")
            while not stop.wait(.2) and encoder.poll() is None and (not camera or camera.poll() is None):
                pass
        finally:
            stop_process(encoder)
            stop_process(camera)
        if not stop.is_set():
            LOG.warning("event=video_sender_retry")
            stop.wait(1.)


def whip_target():
    host = os.getenv("WHIP_HOST", "")
    address = urlsplit(host if "://" in host else f"http://{host}")
    if (address.scheme not in ("http", "https") or not address.hostname or address.username
        or address.password or address.path not in ("", "/") or address.query or address.fragment):
        raise ValueError("WHIP_HOST deve conter apenas host e porta")
    port = address.port or 8889
    scheme = os.getenv("WHIP_AUTH", "")
    secret = os.getenv("WHIP_PASSWORD", "")
    if scheme not in ("basic", "bearer", "none"):
        raise ValueError("defina WHIP_AUTH de acordo com o contrato")
    if scheme != "none" and (not secret or any(c in secret for c in "\r\n")):
        raise ValueError("WHIP_PASSWORD ausente ou inválida")
    auth = None
    if scheme == "basic":
        auth = "Basic " + b64encode(f"{TEAM}:{secret}".encode()).decode()
    elif scheme == "bearer":
        auth = f"Bearer {TEAM}:{secret}"
    http = HTTPSConnection if address.scheme == "https" else HTTPConnection
    return http, address.hostname, port, auth


class WhipProxy:
    """Mantém a credencial somente em memória, fora do config e argv do retransmissor."""
    def __init__(self, target):
        self.target = target
        self.path = f"/{uuid4().hex}{WHIP_PATH}"
        self.lock = Lock()
        self.sessions = {}
        self.status = "Aguardando sinalização"
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_POST(self):
                self.forward()

            do_DELETE = do_PATCH = do_OPTIONS = do_POST

            def forward(self):
                status, headers, body = proxy.forward(self.command, self.path, self.headers, self.rfile)
                self.send_response(status)
                for key, value in headers:
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_port
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def forward(self, method, path, headers, body):
        http, host, port, auth = self.target
        with self.lock:
            if method in ("POST", "OPTIONS"):
                endpoint = WHIP_PATH if path == self.path else None
            else:
                endpoint = self.sessions.get(path)
            if endpoint is None:
                return 404, (), b""
        conn = http(host, port, timeout=6)
        try:
            length = int(headers.get("Content-Length", 0))
            if not 0 <= length <= 65536:
                return 413, (), b""
            outgoing = {key: headers[key] for key in ("Content-Type", "If-Match") if key in headers}
            if auth and not (method == "OPTIONS" and "Access-Control-Request-Method" in headers):
                outgoing["Authorization"] = auth
            conn.request(method, endpoint, body.read(length), outgoing)
            response = conn.getresponse()
            content = response.read(131073)
            if len(content) > 131072:
                raise OSError("resposta WHIP grande demais")
            result_headers = [(key, val) for key, val in response.getheaders()
                              if key.lower() in ("content-type", "etag", "link", "accept-patch")]
            with self.lock:
                if response.status == 201 and method == "POST":
                    location = response.getheader("Location")
                    if not location:
                        raise OSError("sessão WHIP sem Location")
                    proto = "https" if http is HTTPSConnection else "http"
                    origin = f"{proto}://{'[' + host + ']' if ':' in host else host}:{port}"
                    address = urlsplit(urljoin(origin + WHIP_PATH, location))
                    if (address.scheme != proto or address.hostname != host or
                        (address.port or (443 if proto == "https" else 80)) != port or
                        address.username or address.password):
                        raise OSError("Location WHIP em origem diferente")
                    if len(self.sessions) >= 16:
                        self.sessions.pop(next(iter(self.sessions)))
                    local = f"{self.path}/{uuid4().hex}"
                    self.sessions[local] = address.path + ("?" + address.query if address.query else "")
                    result_headers.append(("Location", local))
                    self.status = "SDP aceito pelo servidor"
                elif method == "DELETE":
                    self.sessions.pop(path, None)
                    self.status = "Sessão encerrada"
                elif response.status >= 400:
                    self.status = f"Resposta WHIP {response.status}"
            if response.status >= 300:
                return response.status, (), b""
            return response.status, result_headers, content
        except (OSError, ValueError, HTTPException):
            with self.lock:
                self.status = "Falha de sinalização WHIP"
            return 502, (), b""
        finally:
            conn.close()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)


def mediamtx_config(video, proxy=None):
    base = {"logLevel": "warn", "logDestinations": ["stdout"], "rtmp": False, "hls": False, "srt": False,
            "moq": False, "playback": False}
    if proxy:
        local = f"rtsp://127.0.0.1:{video['rtsp_port']}/pov"
        target = f"whip://127.0.0.1:{proxy.port}{proxy.path}"
        return base | {"logLevel": "info", "webrtc": False, "rtsp": False, "api": False,
                       "paths": {"pov": {"source": local, "rtspTransport": "tcp",
                                         "forward": [{"dest": target}]}}}
    listen = str(ipaddress.IPv4Address(video["listen_ip"]))
    udp_port = integer(video["udp_port"], 1024, 65535)
    source = f"udp+mpegts://{listen}:{udp_port}"
    if video.get("expected_pi_ip"):
        source += "?source=" + str(ipaddress.IPv4Address(video["expected_pi_ip"]))
    rtsp, web, ice, api = (integer(video[name], 1024, 65535)
                           for name in ("rtsp_port", "webrtc_port", "ice_port", "api_port"))
    if len({rtsp, web, ice, api, udp_port}) != 5:
        raise ValueError("portas locais de vídeo devem ser distintas")
    return base | {"rtsp": True, "rtspAddress": f"127.0.0.1:{rtsp}", "rtspTransports": ["tcp"],
                   "webrtc": True, "webrtcAddress": f"127.0.0.1:{web}",
                   "webrtcLocalUDPAddress": f"127.0.0.1:{ice}",
                   "webrtcIPsFromInterfaces": False, "webrtcAdditionalHosts": ["127.0.0.1"],
                   "api": True, "apiAddress": f"127.0.0.1:{api}",
                   "paths": {"pov": {"source": source}}}


class VideoStation:
    def __init__(self, settings):
        self.bin = binary("mediamtx")
        self.settings = settings
        self.root = tempfile.TemporaryDirectory(prefix="rover-video-")
        self.local_config = self.write_config("local", mediamtx_config(settings))
        self.preview = f"http://127.0.0.1:{settings['webrtc_port']}/pov?muted=true"
        self.local = self.relay = self.proxy = None
        self.enabled = False
        self.relay_status = {}
        self.next_start = 0.
        self.local_retry = 0.
        self.lock = Lock()

    def write_config(self, name, config):
        # JSON is a subset of YAML understood by MediaMTX.
        path = Path(self.root.name, name + ".yml")
        path.write_text(json.dumps(config))
        return path

    def launch(self, path, status=None):
        process = subprocess.Popen([self.bin, str(path)], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE if status is not None else subprocess.DEVNULL,
                                   stderr=subprocess.STDOUT, env=subprocess_env())
        if status is not None:
            Thread(target=self.watch_relay, args=(process, status), daemon=True).start()
        return process

    @staticmethod
    def watch_relay(process, status):
        with process.stdout:
            for line in process.stdout:
                if b"[WHIP dest " in line:
                    if b"peer connection established" in line:
                        status["connected"] = True
                        LOG.info("event=whip_peer_connected")
                    elif b" ERR " in line or b" forwarding to " in line:
                        status["connected"] = False
                        if b" ERR " in line:
                            LOG.warning("event=whip_peer_retry")

    def toggle(self, enabled):
        with self.lock:
            if enabled and not self.enabled:
                self.proxy = WhipProxy(whip_target())
                try:
                    self.relay_config = self.write_config("forward", mediamtx_config(self.settings, self.proxy))
                except Exception:
                    self.stop_relay()
                    raise
            self.enabled = enabled
            if not enabled:
                self.stop_relay()

    def step(self):
        now = time.monotonic()
        with self.lock:
            if now >= self.local_retry and (not self.local or self.local.poll() is not None):
                if self.local:
                    LOG.warning("event=video_local_restart exit=%s", self.local.returncode)
                self.local = self.launch(self.local_config)
                self.local_retry = now + 2
            if self.enabled and now >= self.next_start and (not self.relay or self.relay.poll() is not None):
                if self.relay:
                    LOG.warning("event=video_relay_restart exit=%s", self.relay.returncode)
                self.relay_status = {}
                self.relay = self.launch(self.relay_config, self.relay_status)
                self.next_start = now + 2

    def status(self):
        ready = False
        conn = HTTPConnection("127.0.0.1", self.settings["api_port"], timeout=.3)
        try:
            conn.request("GET", "/v3/paths/get/pov")
            response = conn.getresponse()
            if response.status == 200:
                ready = json.loads(response.read(65536)).get("ready") is True
        except (OSError, ValueError, HTTPException):
            pass
        finally:
            conn.close()
        with self.lock:
            whip = self.proxy.status if self.enabled else "Desativada"
            if self.relay and self.relay.poll() is not None:
                whip = "Retransmissor reiniciando"
            elif self.enabled and self.relay_status.get("connected") and whip == "SDP aceito pelo servidor":
                whip = "WebRTC conectado"
            return {"local": ready, "enabled": self.enabled, "whip": whip, "pov": self.preview}

    def stop_relay(self):
        stop_process(self.relay)
        self.relay = None
        if self.proxy:
            self.proxy.close()
            self.proxy = None

    def close(self):
        with self.lock:
            self.stop_relay()
            stop_process(self.local)
            self.root.cleanup()
