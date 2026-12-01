"""Entradas para agente, estação e ferramentas de banco."""
from argparse import ArgumentParser
from contextlib import ExitStack
import json
import logging
from pathlib import Path
import signal
from threading import Event, Thread
import time

from rover.agent import Agent
from rover.config import load, mqtt_settings, strict_json
from rover.contract import ARENA_TOPIC, epoch_ms
from rover.mqtt import MemoryBroker, MemoryClient, PahoClient, agent_bus, monitor_packets, station_bus
from rover.perception import OpenCVCamera, PhysicalVision, PiCamera, VisionWorker
from rover.scenarios import faults_scenario, mission_scenario, round_packet
from rover.sim import SimBoard, SimScene
from rover.station import Station, camera_server, web_server
from rover.video import VideoStation, send_video
from rover.wire import SerialTransport

LOG = logging.getLogger(__name__)
SIM_CONFIG = "config/simulation.json"
HW_CONFIG = "config/hardware.local.json"


def serve(server, stack):
    stack.callback(server.server_close)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stack.callback(server.shutdown)
    return server.server_port


def sim_agent(config, bus):
    settings = load(config or SIM_CONFIG, "SIMULATION")
    return Agent(settings, SimBoard(settings), bus, SimScene())


def run_simulation(args, stop):
    broker = MemoryBroker()
    factory = lambda *a: MemoryClient(broker, *a)
    sim = sim_agent(args.config, agent_bus(factory))
    broker.publish(ARENA_TOPIC, json.dumps(round_packet(epoch_ms())).encode(), 1, True)
    station = Station(station_bus(factory), {}, sim)
    thread = Thread(target=sim.run, args=(stop,), daemon=True)
    with ExitStack() as stack:
        port = serve(web_server(station, args.port), stack)
        LOG.info("event=station_started url=http://127.0.0.1:%s", port)
        thread.start()
        try:
            while thread.is_alive() and not stop.wait(.05):
                station.step()
        finally:
            stop.set()
            thread.join(timeout=3)
            station.bus.close()


def run_agent(args, stop):
    real = args.mode == "HARDWARE"
    settings = load(args.config or (HW_CONFIG if real else SIM_CONFIG), args.mode)
    mqtt = mqtt_settings(allow_anonymous=not real)
    if real:
        import serial  # Check dependency before starting the control loop.
        if not hasattr(signal, "SIGUSR1"):
            raise ValueError("modo físico requer sistema compatível com sinais POSIX")
        analyzer = PhysicalVision(settings.vision)
        source, backend, fps = (settings.vision[key] for key in ("source", "backend", "fps"))
        camera = (PiCamera(source, analyzer.size, fps) if backend == "picamera2"
                  else OpenCVCamera(source, backend, analyzer.size, fps))
        worker = VisionWorker(camera, analyzer)
        link, scene = SerialTransport(settings.serial), None
    else:
        worker, link, scene = None, SimBoard(settings), SimScene()
    with ExitStack() as stack:
        if worker:
            stack.callback(worker.close)
            serve(camera_server(worker), stack)
        bus = agent_bus(lambda filters, will: PahoClient(mqtt, filters, will))
        robot = Agent(settings, link, bus, scene, worker)
        if hasattr(signal, "SIGUSR1"):
            signal.signal(signal.SIGUSR1, lambda *_: robot.events.put("rearm"))
            signal.signal(signal.SIGUSR2, lambda *_: robot.events.put("capture"))
        LOG.info("event=agent_started mode=%s", settings.mode)
        robot.run(stop)


def run_station(args, stop):
    config = strict_json(Path(args.config).read_bytes())
    mqtt = None if args.video_only else mqtt_settings(allow_anonymous=args.local_broker)
    with ExitStack() as stack:
        video = VideoStation(config["video"]) if args.video or args.video_only else None
        if video:
            stack.callback(video.close)
        bus = None
        if mqtt is not None:
            bus = station_bus(lambda filters: PahoClient(mqtt, filters))
            stack.callback(bus.close)
        station = Station(bus, config, video=video)
        port = serve(web_server(station, args.port if args.port is not None else config["http_port"]), stack)
        LOG.info("event=station_started url=http://127.0.0.1:%s", port)
        while not stop.wait(.1):
            station.step()


def cli():
    parser = ArgumentParser(prog="python -m rover")
    commands = parser.add_subparsers(dest="command", required=True)

    sim = commands.add_parser("sim")
    sim.add_argument("--config")
    sim.add_argument("--port", type=int, default=8080)

    commands.add_parser("scenarios")
    commands.add_parser("mqtt-monitor", help="mostra telemetria e comandos da equipe recebidos do broker")

    agent = commands.add_parser("agent")
    agent.add_argument("--mode", choices=("SIMULATION", "HARDWARE"), required=True)
    agent.add_argument("--config")

    station = commands.add_parser("station")
    station.add_argument("--config", default="config/gs.json")
    station.add_argument("--port", type=int)
    station_video = station.add_mutually_exclusive_group()
    station_video.add_argument("--video", action="store_true", help="habilita vídeo com MQTT")
    station_video.add_argument("--video-only", action="store_true", help="teste local das câmeras sem MQTT ou WHIP")
    station.add_argument("--local-broker", action="store_true")

    video = commands.add_parser("video-send")
    video.add_argument("--source", choices=("test", "agent", "rpicam", "mac-camera"), default="test")
    video.add_argument("--camera-index", type=int, default=0, help="índice AVFoundation para mac-camera")
    video.add_argument("--fps", type=int, default=24)
    video.add_argument("--kbps", type=int, default=1200)
    video.add_argument("--host", default="127.0.0.1")
    video.add_argument("--port", type=int, default=5000)

    arena = commands.add_parser("sim-arena")
    arena.add_argument("--seconds", type=int, default=180)

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s level=%(levelname)s %(message)s")
    stop = Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stop.set())
    try:
        if args.command == "sim":
            run_simulation(args, stop)
        elif args.command == "agent":
            run_agent(args, stop)
        elif args.command == "station":
            run_station(args, stop)
        elif args.command == "mqtt-monitor":
            monitor_packets(mqtt_settings(), stop)
        elif args.command == "scenarios":
            for scenario in (mission_scenario, faults_scenario):
                print(json.dumps(scenario(), ensure_ascii=False))
        elif args.command == "video-send":
            send_video(args.source, args.fps, args.kbps, args.host, args.port, stop, args.camera_index)
        else:
            send_sim_arena(args.seconds, stop)
    except (ValueError, OSError, ImportError, KeyError, TypeError) as error:
        # Runtime exceptions from serial/network libraries may include connection settings.
        if isinstance(error, ValueError):
            LOG.error("event=startup_failed detail=%s", error)
        else:
            LOG.error("event=startup_failed type=%s", type(error).__name__)
        return 1
    return 0


def send_sim_arena(seconds, stop):
    from rover.config import integer
    from rover.contract import PREFIX

    integer(seconds, 10, 3600)
    host, port, transport, password = mqtt_settings(allow_anonymous=True)
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("gerador de arena simulado aceita apenas o broker local")
    bus = PahoClient((host, port, transport, password), ((PREFIX + "status", 1),))
    try:
        deadline = time.monotonic() + 6
        while not bus.inbox.online and not stop.wait(.05):
            if time.monotonic() > deadline:
                raise OSError("broker de simulação indisponível")
        if not stop.is_set():
            data = round_packet(epoch_ms())
            data.update(time_limit_ms=seconds*1000, round_id=f"sim-{data['ts']}")
            if not bus.publish(ARENA_TOPIC, json.dumps(data).encode(), 1, True, wait=True):
                raise OSError("falha ao publicar rodada simulada")
    finally:
        bus.close()


if __name__ == "__main__":
    raise SystemExit(cli())
