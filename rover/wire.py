"""Link serial Pi–ESP32. Cada solicitação recebe confirmação com o mesmo ID."""
from dataclasses import dataclass
import binascii
import re
import secrets
import time
from typing import Protocol

VERSION = 1
MAX_FRAME = 256
MAX_ID = 2**31 - 1
MOTION_LEASE_MS = 180
FIELD = re.compile(r"[A-Za-z0-9_.-]{1,32}\Z")
COMMANDS = frozenset(("GET_STATUS", "GET_TELEMETRY", "ARM", "HEARTBEAT", "SET_VELOCITY",
                      "SET_MOTOR_SPEED", "SET_SERVO_ANGLE", "SET_COLLECTOR_POSITION",
                      "STOP", "EMERGENCY_STOP"))


@dataclass(frozen=True)
class Frame:
    session: int
    seq: int
    op: str
    fields: tuple[str, ...] = ()

    def encode(self):
        if not 0 <= self.session <= MAX_ID or not 1 <= self.seq <= MAX_ID:
            raise ValueError("ID serial inválido")
        if not all(isinstance(value, str) and FIELD.fullmatch(value) for value in (self.op, *self.fields)):
            raise ValueError("campo serial inválido")
        payload = "|".join(map(str, (VERSION, self.session, self.seq, self.op, *self.fields))).encode("ascii")
        data = payload + f"|{binascii.crc_hqx(payload, 0xffff):04X}\n".encode("ascii")
        if len(data) > MAX_FRAME:
            raise ValueError("quadro serial grande demais")
        return data

    @classmethod
    def decode(cls, data):
        if not data.endswith(b"\n") or not 13 <= len(data) <= MAX_FRAME:
            raise ValueError("quadro serial incompleto")
        payload, sep, checksum = data[:-1].rpartition(b"|")
        if not sep or not re.fullmatch(rb"[0-9A-F]{4}", checksum):
            raise ValueError("CRC malformado")
        if int(checksum, 16) != binascii.crc_hqx(payload, 0xffff):
            raise ValueError("CRC inválido")
        version, session, seq, op, *fields = payload.decode("ascii").split("|")
        if version != str(VERSION) or not session.isdecimal() or not seq.isdecimal():
            raise ValueError("versão ou IDs inválidos")
        result = cls(int(session), int(seq), op, tuple(fields))
        if result.encode() != data:
            raise ValueError("formato serial inválido")
        return result


@dataclass(frozen=True)
class SensorSample:
    ticks: tuple[int, ...]
    volts: float
    percent: float
    amps: float
    distance: float | None
    captured: bool | None
    armed: bool


class RobotTransport(Protocol):
    def request(self, message: Frame, now: float) -> Frame: ...
    def close(self) -> None: ...


class SerialTransport:
    def __init__(self, config):
        self.config = config
        self.port = None

    def request(self, message, now):
        import serial
        try:
            if self.port is None:
                self.port = serial.Serial(self.config["port"], self.config["baud"], timeout=0,
                                          write_timeout=self.config["timeout_s"], exclusive=True)
            deadline = time.monotonic() + self.config["timeout_s"]
            self.port.write(message.encode())
            line = bytearray()
            overflow = False
            while time.monotonic() < deadline:
                chunk = self.port.read(min(512, self.port.in_waiting or 1))
                if not chunk:
                    time.sleep(.001)
                for byte in chunk:
                    if not overflow:
                        line.append(byte)
                        overflow = len(line) > MAX_FRAME
                    if byte == 10:
                        if not overflow:
                            try:
                                response = Frame.decode(bytes(line))
                            except ValueError:
                                response = None
                            if response and (response.session, response.seq) == (message.session, message.seq):
                                return response
                        overflow = False
                        line.clear()
            raise TimeoutError("ESP32 sem confirmação")
        except (OSError, serial.SerialException):
            self.close()
            raise OSError("falha no enlace serial") from None

    def close(self):
        if self.port is not None:
            self.port.close()
            self.port = None


class BoardClient:
    def __init__(self, transport: RobotTransport, profile, channels):
        self.transport = transport
        self.profile = profile
        self.channels = channels
        self.session = 0
        self.seq = 0

    def call(self, op, now, *fields, session=None):
        self.seq += 1
        message = Frame(self.session if session is None else session, self.seq, op, tuple(map(str, fields)))
        response = self.transport.request(message, now)
        if (message.session, message.seq) != (response.session, response.seq) or response.op != "ACK":
            raise OSError(f"ESP32 rejeitou {op}")
        return response.fields

    def probe(self, now):
        from rover.config import integer
        profile, ready, armed, challenge = self.call("GET_STATUS", now, session=0)
        if profile != self.profile or ready != "1" or armed not in ("0", "1"):
            raise OSError("ESP32 sem perfil válido ou com intertravamento ativo")
        return integer(int(challenge), 1, MAX_ID), armed == "1"

    def arm(self, now):
        challenge, armed = self.probe(now)
        if armed:
            raise OSError("ESP32 deve estar desarmado antes do rearme")
        new_session = secrets.randbelow(MAX_ID) + 1
        self.call("ARM", now, challenge, session=new_session)
        self.session = new_session

    def stop(self, now, emergency=False):
        try:
            self.call("EMERGENCY_STOP" if emergency else "STOP", now, session=0)
        finally:
            self.session = 0

    def telemetry(self, now):
        from rover.config import integer, number
        fields = self.call("GET_TELEMETRY", now, session=0)
        if len(fields) != self.channels + 6:
            raise ValueError("telemetria serial incompleta")
        volts, percent, amps, distance, capture, armed, *ticks = fields
        if capture not in ("0", "1", "NA") or armed not in ("0", "1"):
            raise ValueError("estado serial inválido")
        return SensorSample(
            tuple(integer(int(tick), -(2**31), MAX_ID) for tick in ticks),
            number(float(volts), 0, 100), number(float(percent), 0, 100), number(float(amps), -1000, 1000),
            None if distance == "NA" else number(float(distance), 0, 100),
            None if capture == "NA" else capture == "1", armed == "1")
