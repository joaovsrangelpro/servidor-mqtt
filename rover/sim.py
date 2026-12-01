"""Planta diferencial, câmera sintética e ESP32 simulado, com injeção de falhas."""
from dataclasses import dataclass
import math
import struct
import zlib

from rover.config import ARTIFACTS, JOINTS, integer
from rover.drive import clamp, wrap
from rover.perception import CameraFrame, Detection, Tag, View
from rover.wire import COMMANDS, MOTION_LEASE_MS, Frame, MAX_ID

LINK_TIMEOUT = .20
MOTION_TIMEOUT = MOTION_LEASE_MS / 1000


@dataclass
class Artifact:
    x: float = 1.45
    y: float = .10
    tag: int = 11
    kind: str = ARTIFACTS[3]


class SimBoard:
    def __init__(self, settings):
        self.cfg = settings
        self.connected, self.interlock, self.stalled = True, False, False
        self.session, self.seq, self.challenge = 0, 0, 81031
        self.last_link = self.last_motion = -math.inf
        self.motion_lease = MOTION_TIMEOUT
        self.last_now = None
        self.pwm = [0.] * len(settings.drive.channels)
        self.speed = self.pwm.copy()
        self.ticks = self.pwm.copy()
        self.joints = [0.] * len(JOINTS)
        for joint in settings.joints.values():
            self.joints[joint.channel] = joint.physical(joint.initial)
        self.obstacle = 4.
        self.captured = None
        self.battery = 100.

    def stop(self):
        self.session = 0
        self.pwm[:] = [0.] * len(self.pwm)
        self.speed[:] = self.pwm

    def advance(self, now):
        dt = 0 if self.last_now is None else max(0, now - self.last_now)
        self.last_now = now
        if self.interlock or now - self.last_link >= LINK_TIMEOUT:
            self.stop()
        elif now - self.last_motion >= self.motion_lease:
            self.pwm[:] = [0.] * len(self.pwm)
            self.speed[:] = self.pwm
        for i, command in enumerate(self.pwm):
            target = 0. if self.stalled else command * self.cfg.drive.wheel_max
            self.speed[i] += (target - self.speed[i]) * (1 - math.exp(-dt / .07))
            self.ticks[i] += self.speed[i] * dt / self.cfg.drive.metres_per_tick
        self.battery = max(0., self.battery - dt * .006 * (1 + sum(map(abs, self.pwm))))

    def request(self, message, now):
        self.advance(now)
        if not self.connected:
            raise TimeoutError("serial simulada desconectada")
        frame = Frame.decode(message.encode())
        try:
            fields = self.execute(frame, now)
            response = Frame(frame.session, frame.seq, "ACK", tuple(map(str, fields)))
        except (ValueError, TypeError):
            response = Frame(frame.session, frame.seq, "ERR", ("INVALID",))
        return Frame.decode(response.encode())

    def execute(self, frame, now):
        op, fields = frame.op, frame.fields
        if frame.session == 0 and not fields:
            if op in ("STOP", "EMERGENCY_STOP"):
                self.stop()
                return ()
            if op == "GET_STATUS":
                return self.cfg.serial["profile"], int(not self.interlock), int(bool(self.session)), self.challenge
            if op == "GET_TELEMETRY":
                amps = .4 + sum(map(abs, self.pwm)) * 2
                return (f"{11+self.battery*.016:.3f}", f"{self.battery:.3f}", f"{amps:.3f}",
                        f"{self.obstacle:.3f}", "NA" if self.captured is None else int(self.captured),
                        int(bool(self.session)), *(round(t) for t in self.ticks))
        if (op == "ARM" and frame.session and not self.session and not self.interlock and
            fields == (str(self.challenge),)):
            self.session, self.seq, self.last_link = frame.session, frame.seq, now
            self.challenge = self.challenge % MAX_ID + 1
            return ()
        if op not in COMMANDS or not frame.session or frame.session != self.session or frame.seq <= self.seq:
            raise ValueError("sessão inválida")
        self.seq = frame.seq
        values = tuple(map(float, fields))
        if op == "HEARTBEAT" and not fields:
            pass
        elif op == "SET_MOTOR_SPEED" and len(values) in (len(self.pwm), len(self.pwm) + 1):
            count = len(self.pwm)
            pwm = values[:count]
            if not all(abs(p) <= self.cfg.drive.pwm_max for p in pwm):
                raise ValueError("PWM fora dos limites")
            lease = integer(int(fields[-1]), 1, MOTION_LEASE_MS) if len(values) > count else MOTION_LEASE_MS
            self.pwm[:] = pwm
            self.motion_lease = lease / 1000
            self.last_motion = now
        elif op == "SET_VELOCITY" and len(values) == 2 and all(abs(p) <= 1 for p in values):
            linear, angular = values
            self.pwm[:] = [clamp(linear + side*angular, self.cfg.drive.pwm_max)
                           for side in self.cfg.drive.channels]
            self.motion_lease = MOTION_TIMEOUT
            self.last_motion = now
        elif op in ("SET_SERVO_ANGLE", "SET_COLLECTOR_POSITION"):
            if op == "SET_SERVO_ANGLE" and len(values) != 2:
                raise ValueError("junta inválida")
            changes = enumerate(values) if op == "SET_COLLECTOR_POSITION" else [(values[0], values[1])]
            limits = {j.channel: j for j in self.cfg.joints.values()}
            proposed = self.joints.copy()
            for channel, angle in changes:
                if channel not in limits or (op == "SET_COLLECTOR_POSITION" and len(values) != 3):
                    raise ValueError("junta inválida")
                joint = limits[channel]
                if not joint.minimum <= angle <= joint.maximum:
                    raise ValueError("limite de servo")
                proposed[int(channel)] = angle
            if not values:
                raise ValueError("junta inválida")
            self.joints = proposed
        else:
            raise ValueError("comando inválido")
        self.last_link = now
        return ()

    def close(self):
        pass


class SimScene:
    def __init__(self):
        self.artifact = Artifact()
        self.delivered = False
        self.occluded = False
        self.capture_allowed = True
        self.view = View(0)

    def observe(self, now, pose, phase, board):
        if phase == "CONFIRM" and self.capture_allowed and self.view.objects:
            board.captured = (math.hypot(self.artifact.x - pose.x, self.artifact.y - pose.y) <= .42)
        elif phase == "RELEASE" and board.captured:
            self.delivered = True
            board.captured = False
        dx, dy = self.artifact.x - pose.x, self.artifact.y - pose.y
        distance = math.hypot(dx, dy)
        angle = wrap(math.atan2(dy, dx) - pose.yaw)
        if self.delivered or self.occluded or abs(angle) > .55 or distance > 2.8:
            self.view = View(now)
        else:
            center = .5 - .8 * angle
            half = min(.22, .07 / max(.1, distance))
            box = (max(0, center-half), .54-half, min(1, center+half), .54+half)
            tag = Tag(self.artifact.tag, (center, .54), distance, angle)
            obj = Detection("cilindro_azul", .97, box, self.artifact.kind, angle, distance)
            self.view = View(now, (obj,), (tag,))
        return self.view

    def read(self):
        width, height = 640, 480
        return CameraFrame(width, height, b"".join(self.rows(False, bgr=True)))

    def close(self):
        pass

    def rows(self, arena, bgr=False):
        width, height = 640, 480
        view = self.view
        box = view.objects[0].box if view.objects and not arena else None

        def pixel(color):
            return bytes(color[::-1] if bgr else color)

        for y in range(height):
            color = (28, 39 + y//16, 54 + y//16) if y < 230 else (72+y//12, 53+y//17, 39+y//22)
            if y % 80 in (0, 1):
                color = tuple(component + 23 for component in color)
            row = pixel(color) * width
            if box and int(box[1]*height) <= y <= int(box[3]*height):
                a, b = int(box[0]*width), int(box[2]*width)
                row = row[:a*3] + pixel((34, 179, 232)) * (b-a) + row[b*3:]
            if arena and 230 <= y < 269:
                row = row[:311*3] + pixel((36, 190, 154))*40 + row[351*3:]
            yield row

    def frame(self, arena=False):
        """Renderiza um PNG sintético sem bibliotecas de vídeo."""
        width, height = 640, 480
        scanlines = b"".join(b"\x00" + row for row in self.rows(arena))

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(scanlines, 1)) + chunk(b"IEND", b""))
