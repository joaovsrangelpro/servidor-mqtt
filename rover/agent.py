"""Arbitragem de segurança e integração da missão com o ESP32 e o MQTT."""
import logging
import math
from queue import SimpleQueue
import time

from rover.collector import Collector
from rover.contract import ARENA_TOPIC, PREFIX, Arena, decode_command, epoch_ms
from rover.drive import BoardHardware, Drive
from rover.mqtt import publish_telemetry
from rover.navigation import Mission
from rover.perception import Tracks, View
from rover.wire import MOTION_LEASE_MS, BoardClient

LOG = logging.getLogger(__name__)
DEADMAN_S = .40


class Agent:
    def __init__(self, settings, serial, bus, scene=None, vision=None, clock=time.monotonic, *, wall_clock=epoch_ms):
        self.cfg, self.bus, self.scene, self.vision = settings, bus, scene, vision
        self.clock, self.wall_clock = clock, wall_clock
        self.board = BoardClient(serial, settings.serial["profile"], len(settings.drive.channels))
        self.io = BoardHardware(self.board)
        self.drive = Drive(settings.drive)
        self.collector = Collector(settings, self.io)
        self.tracks = Tracks(settings.vision)
        self.mission = Mission(settings.navigation, self.collector, self.detected, self.collected)
        self.mode, self.fault, self.armed = "MANUAL", "rearme necessário", False
        self.events = SimpleQueue()
        self.arena, self.round_id, self.last_tick, self.last_frame = None, None, None, -math.inf
        self.last_battery, self.last_probe = -math.inf, -math.inf
        self.generation, self.online = None, False
        self.motion, self.last_velocity = (0., 0.), -math.inf
        self.command_floor_ms, self.command_timestamps = 0, {}
        self.last_sample = None
        self.manual_release = False
        self.reported, self.mission_tags = {}, {}
        self.now_ms = self.wall_clock()
        self.snapshot = {}

    def detected(self, obj):
        payload = {"artifact": obj.artifact, "conf": round(obj.confidence, 4)}
        if obj.tag is not None:
            payload["tag"] = obj.tag
            self.mission_tags[obj.tag] = "ENCONTRADA"
        self.publish("detection", payload)

    def collected(self, obj):
        if obj.tag is not None:
            self.mission_tags[obj.tag] = "COLETADA"

    def publish(self, name, value, wait=False):
        return publish_telemetry(self.bus, name, value, wait, clock=self.wall_clock)

    def halt(self, now, reason, emergency=True):
        self.armed, self.fault, self.mode = False, reason, "MANUAL"
        self.motion, self.last_velocity = (0., 0.), -math.inf
        self.collector.hold()
        self.mission.reset(now)
        self.manual_release = False
        self.drive.reset()
        try:
            self.io.stop(now, emergency)
        except (OSError, ValueError):
            self.board.transport.close()
        LOG.warning("event=rover_disarmed reason=%s", reason)

    def rearm(self, now):
        if self.armed or not self.online or self.last_sample is None:
            return
        if self.vision:
            with self.vision.lock:
                if self.vision.failed or now - self.vision.view.timestamp > self.cfg.navigation["target_timeout_s"]:
                    return
        try:
            self.board.arm(now)
        except (OSError, ValueError):
            self.halt(now, "falha no rearme serial")
            return
        self.armed, self.fault = True, None
        self.command_floor_ms = self.now_ms
        self.command_timestamps.clear()
        self.motion, self.last_velocity = (0., 0.), -math.inf
        self.collector.rearm()

    def arena_packet(self, raw, now):
        arena = Arena.decode(raw)
        if self.arena and arena.ts < self.arena.ts and self.arena.round_id == arena.round_id:
            return
        new_round = self.round_id != arena.round_id
        self.arena, self.round_id = arena, arena.round_id
        if new_round:
            if self.mode == "AUTONOMO":
                self.halt(now, "rodada alterada")
            self.mission.reset(now, new_round=True)
            self.mission_tags.clear()

    def change_mode(self, mode, now):
        if not self.armed or self.mode == mode:
            return
        if mode == "MANUAL" and self.mission.protected:
            return
        if mode == "AUTONOMO" and self.cfg.navigation["require_round"] and (
            self.arena is None or not self.arena.running(self.now_ms)
        ):
            return
        if self.mission.phase == "CONFIRM" and mode == "MANUAL":
            return
        self.io.command(tuple(0. for _ in self.drive.cfg.channels), now)
        self.mode = mode
        self.manual_release = False
        self.command_floor_ms = self.now_ms
        self.motion, self.last_velocity = (0., 0.), -math.inf
        self.drive.reset()
        self.mission.reset(now)
        self.collector.hold()
        self.collector.rearm()

    def process(self, packet, now):
        if packet.topic == ARENA_TOPIC:
            self.arena_packet(packet.payload, now)
            return
        if packet.retain or not packet.topic.startswith(PREFIX + "cmd/"):
            return
        name = packet.topic.removeprefix(PREFIX + "cmd/")
        value, timestamp = decode_command(name, packet.payload, self.now_ms)
        if name == "stop":
            self.halt(now, "parada solicitada")
        elif self.armed:
            if self.cfg.mode == "HARDWARE":
                if (timestamp is None or timestamp < self.command_floor_ms
                    or timestamp <= self.command_timestamps.get(name, -1)):
                    raise ValueError("timestamp antigo ou ausente em atuação física")
                self.command_timestamps[name] = timestamp
            if name == "mode":
                self.change_mode(value, now)
            elif self.mode == "MANUAL" and name == "vel" and now - packet.received < DEADMAN_S:
                self.motion, self.last_velocity = value, packet.received
            elif self.mode == "MANUAL" and name in ("arm", "arm_joint", "arm_preset", "gripper"):
                if self.motion != (0., 0.) or any(abs(speed) > .03 for speed in self.drive.speed):
                    return
                if isinstance(value, str):
                    self.collector.preset(value)
                    self.manual_release = value == "RELEASE" and self.mission.carrying
                else:
                    self.collector.manual(value)
                    self.manual_release = False

    def publish_state(self):
        manual_collection = self.mode == "MANUAL" and self.collector.moving and self.collector.stage not in ("HOLD", "HOME")
        state = "COLETA" if manual_collection else self.mission.state
        for name, value in (("state", state), ("mode", self.mode)):
            if self.reported.get(name) != value and self.publish(name, value):
                self.reported[name] = value

    def publish_mission(self):
        if self.reported.get("mission") != self.mission_tags:
            tags = [{"id": tag, "status": status} for tag, status in sorted(self.mission_tags.items())]
            if self.publish("mission", {"tags": tags}):
                self.reported["mission"] = self.mission_tags.copy()

    def tick(self, now=None, now_ms=None):
        now = self.clock() if now is None else now
        self.now_ms = self.wall_clock() if now_ms is None else now_ms
        dt = 1 / self.cfg.control_hz if self.last_tick is None else max(.001, now - self.last_tick)
        self.last_tick = now
        connected, generation, packets = self.bus.inbox.poll()
        if generation != self.generation:
            # A generation change while online can include a full reconnect
            # between ticks. The startup transition has no session to lose.
            if self.online:
                self.halt(now, "conexão MQTT interrompida")
                self.arena = None
            self.generation, self.online = generation, connected
            if self.online:
                self.reported.clear()
        if self.online and "status" not in self.reported and self.publish("status", "online"):
            self.reported["status"] = "online"
        stop_received = False
        for packet in packets:
            try:
                self.process(packet, now)
                stop_received |= packet.topic == PREFIX + "cmd/stop" and not packet.retain
            except (KeyError, TypeError, ValueError, OverflowError):
                LOG.debug("event=invalid_input")
            except OSError:
                self.halt(now, "falha de comunicação ESP32")
                break
        if self.armed and self.mode == "MANUAL" and self.motion != (0., 0.) and now - self.last_velocity >= DEADMAN_S:
            self.halt(now, "homem-morto", emergency=False)
        if self.armed and (dt > .16 or not self.online):
            self.halt(now, "perda de ciclo de controle ou MQTT")
        if self.armed and self.mode == "AUTONOMO" and self.cfg.navigation["require_round"] and (
            self.arena is None or not self.arena.running(self.now_ms)
        ):
            self.halt(now, "rodada em pausa ou encerrada")
        if not self.armed and now - self.last_probe >= .35:
            self.last_probe = now
            try:
                self.last_sample = self.board.telemetry(now)
            except (OSError, ValueError, TypeError):
                self.last_sample = None
        while not self.events.empty():
            event = self.events.get()
            if event == "rearm" and not stop_received:
                self.rearm(now)
            elif event == "capture" and self.mission.phase == "CONFIRM":
                self.mission.confirmed = True
            elif event == "capture" and self.manual_release and self.collector.done:
                self.mission.carrying = self.manual_release = False
            elif (event == "safe" and self.cfg.mode == "SIMULATION" and self.armed and self.mode == "MANUAL"
                  and self.motion == (0., 0.) and not any(abs(speed) > .03 for speed in self.drive.speed)):
                try:
                    self.collector.safe()
                except ValueError:
                    self.halt(now, "posição segura inacessível pela trajetória atual")

        view = View(-math.inf)
        if self.scene:
            phase = "RELEASE" if self.manual_release and self.collector.done else self.mission.phase
            view = self.scene.observe(now, self.drive.pose, phase, self.board.transport)
        elif self.vision:
            with self.vision.lock:
                view = self.vision.view
        if view.timestamp > self.last_frame and view.timestamp > -math.inf:
            self.view = self.tracks.update(view)
            self.last_frame = view.timestamp
        try:
            if self.armed:
                self.last_sample = self.board.telemetry(now)
                if not self.last_sample.armed:
                    raise OSError("watchdog físico desarmado")
                self.drive.observe(self.io.ticks(self.last_sample), dt)
                if self.mode == "AUTONOMO":
                    if now - view.timestamp > self.cfg.navigation["target_timeout_s"]:
                        raise OSError("percepção desatualizada")
                    demand = self.mission.tick(now, self.drive.pose, self.view, self.last_sample, self.arena)
                else:
                    if self.manual_release and self.collector.done and self.last_sample.captured is False:
                        self.mission.carrying = self.manual_release = False
                    if now - view.timestamp <= self.cfg.navigation["target_timeout_s"]:
                        for obj in self.mission.eligible(self.view.objects, self.arena):
                            self.mission.report(obj)
                    demand = self.motion if not self.collector.moving else (0., 0.)
                was_moving = any(self.drive.target)
                if demand == (0., 0.):
                    if was_moving:
                        self.drive.reset_control()
                    pwm = tuple(0. for _ in self.drive.cfg.channels)
                else:
                    pwm = self.drive.control(*demand, dt)
                actuation_now = self.clock()
                ttl_ms = None
                if self.mode == "MANUAL" and demand != (0., 0.):
                    ttl_ms = min(MOTION_LEASE_MS, math.ceil((self.last_velocity + DEADMAN_S - actuation_now)*1000))
                if ttl_ms is not None and ttl_ms <= 0:
                    self.halt(actuation_now, "homem-morto", emergency=False)
                else:
                    if demand == (0., 0.) and not was_moving:
                        self.board.call("HEARTBEAT", actuation_now)
                    else:
                        self.io.command(pwm, actuation_now, ttl_ms)
                    self.collector.tick(actuation_now, dt)
        except (OSError, ValueError, TypeError) as exc:
            LOG.warning("event=control_failure kind=%s", type(exc).__name__)
            self.halt(now, "falha de controle, percepção ou ESP32")
            self.last_sample = None

        if self.online:
            self.publish_state()
            self.publish_mission()
            if self.last_sample and now - self.last_battery >= .7:
                volts, percent, amps = self.io.battery(self.last_sample)
                if self.publish("battery", {"v": volts, "pct": percent, "i": amps}):
                    self.last_battery = now

        self.snapshot = {"phase": self.mission.phase, "complete": self.mission.completed, "armed": self.armed,
                         "fault": self.fault, "pose": vars(self.drive.pose).copy(), "joints": self.collector.position.copy()}

    def run(self, stop):
        tick_s = 1 / self.cfg.control_hz
        try:
            while not stop.is_set():
                start = time.monotonic()
                self.tick(start)
                stop.wait(max(0, tick_s - (time.monotonic() - start)))
        finally:
            self.halt(time.monotonic(), "encerramento", emergency=False)
            self.publish_state()
            if self.publish("status", "offline", wait=True):
                self.bus.close()
            else:
                # An abrupt disconnect leaves the broker responsible for the Last Will.
                from rover.mqtt import MemoryClient
                if isinstance(self.bus, MemoryClient):
                    self.bus.close(abrupt=True)
                else:
                    self.bus.close_abrupt()
            self.board.transport.close()
            if self.vision:
                self.vision.close()
