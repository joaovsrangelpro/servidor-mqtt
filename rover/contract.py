"""Esquemas e serialização MQTT do contrato da competição ENG4061."""
from dataclasses import dataclass
import json
import time

from rover.config import ARTIFACTS, JOINTS, PRESETS, TEAM, integer, number, strict_json

PREFIX = f"rover/{TEAM}/"
ARENA_TOPIC = "arena/state"
ARENA_QOS = 1
STATES = ("IDLE", "BUSCA", "NAVEGACAO", "BUSCA_ARTEFATO", "ARTEFATO_ENCONTRADO", "COLETA")
MODES = ("MANUAL", "AUTONOMO")
STATUSES = ("online", "offline")
TAG_STATUSES = ("ENCONTRADA", "COLETADA")
RUN_STATES = ("IDLE", "RUNNING", "PAUSED", "DONE")
MAX_TIMESTAMP = 2**53 - 1
TELEMETRY = {
    "status": (1, True), "state": (1, True), "mode": (1, True),
    "battery": (0, False), "detection": (1, False), "mission": (1, True)
}
COMMAND_QOS = {"vel": 0, "stop": 1, "mode": 1, "arm": 0, "gripper": 1,
               "arm_joint": 1, "arm_preset": 1}
PAYLOAD_LIMIT = 65536


def epoch_ms():
    return time.time_ns() // 1_000_000


def object_json(raw):
    if len(raw) > PAYLOAD_LIMIT:
        raise ValueError("payload excede limite")
    value = strict_json(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    if not isinstance(value, dict):
        raise ValueError("objeto JSON esperado")
    return value


def json_payload(value):
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    if len(raw) > PAYLOAD_LIMIT:
        raise ValueError("payload excede limite")
    return raw


def fields(value, required, optional=()):
    required = set(required)
    if not isinstance(value, dict) or not required <= value.keys() <= required.union(optional):
        raise ValueError("campos do payload inválidos")


def enum(value, allowed):
    if value not in allowed:
        raise ValueError("valor fora do enum")
    return value


def timestamp(value):
    return integer(value, 0, MAX_TIMESTAMP)


def tag_id(value):
    return integer(value, 0, 1_000_000)


def validate_telemetry(name, value):
    if name == "status":
        return enum(value, STATUSES)
    if name in ("state", "mode"):
        fields(value, ("ts", name))
        enum(value[name], STATES if name == "state" else MODES)
    elif name == "battery":
        fields(value, ("ts", "v", "pct", "i"))
        number(value["v"], 0, 100)
        number(value["pct"], 0, 100)
        number(value["i"], -1000, 1000)
    elif name == "detection":
        fields(value, ("ts", "artifact", "conf"), ("tag",))
        enum(value["artifact"], ARTIFACTS)
        number(value["conf"], 0, 1)
        if "tag" in value:
            tag_id(value["tag"])
    elif name == "mission":
        fields(value, ("ts", "tags"))
        tags = value["tags"]
        if not isinstance(tags, list):
            raise ValueError("tags deve ser um array")
        seen = set()
        for row in tags:
            fields(row, ("id", "status"))
            tag = tag_id(row["id"])
            enum(row["status"], TAG_STATUSES)
            if tag in seen:
                raise ValueError("tag duplicada na missão")
            seen.add(tag)
    else:
        raise ValueError("telemetria desconhecida")
    timestamp(value["ts"])
    return value


def encode_telemetry(name, value, clock=epoch_ms):
    if name == "status":
        return validate_telemetry(name, value).encode("ascii")
    if name in ("state", "mode"):
        value = {name: value}
    if not isinstance(value, dict) or "ts" in value:
        raise ValueError("parâmetros de telemetria inválidos")
    payload = {"ts": clock(), **value}
    return json_payload(validate_telemetry(name, payload))


def decode_telemetry(name, raw):
    value = raw.decode("ascii") if name == "status" else object_json(raw)
    return validate_telemetry(name, value)


def command_arguments(name, payload):
    optional = ("ts",)
    if name == "vel":
        fields(payload, ("linear", "angular"), optional)
        return number(payload["linear"], -1, 1), number(payload["angular"], -1, 1)
    if name == "mode":
        fields(payload, ("mode",), optional)
        return enum(payload["mode"], MODES)
    if name == "arm":
        fields(payload, ("joints",), (*optional, "preset"))
        joints = payload["joints"]
        if not isinstance(joints, list) or len(joints) != len(JOINTS):
            raise ValueError("um ângulo por junta é obrigatório")
        if "preset" in payload and (not isinstance(payload["preset"], str) or not payload["preset"].strip()):
            raise ValueError("nome de preset inválido")
        return {joint: number(angle, 0, 180) for joint, angle in zip(JOINTS, joints)}
    if name == "arm_joint":
        fields(payload, ("joint", "angle"), optional)
        return {enum(payload["joint"], JOINTS): number(payload["angle"], 0, 180)}
    if name == "arm_preset":
        fields(payload, ("preset",), optional)
        return enum(payload["preset"], PRESETS)
    if name == "gripper":
        fields(payload, ("action",), optional)
        return "RELEASE" if enum(payload["action"], ("open", "close")) == "open" else "COLLECT"
    if name == "stop":
        fields(payload, (), optional)
        return None
    raise ValueError("comando desconhecido")


def encode_command(name, value, *, issued_ms=None, clock=epoch_ms):
    if not isinstance(value, dict) or "ts" in value:
        raise ValueError("parâmetros de comando inválidos")
    command_arguments(name, value)
    now_ms = timestamp(clock())
    if issued_ms is not None and not -100 <= now_ms - timestamp(issued_ms) <= 250:
        raise ValueError("teleoperação expirou na ground station")
    payload = {"ts": now_ms, **value}
    qos = 1 if name == "arm" and "preset" in value else COMMAND_QOS[name]
    return json_payload(payload), qos


def decode_command(name, raw, now_ms):
    payload = {} if not raw and name == "stop" else object_json(raw)
    ts = timestamp(payload["ts"]) if "ts" in payload else None
    if ts is not None and name != "stop" and not -100 <= now_ms - ts <= (350 if name == "vel" else 2500):
        raise ValueError("timestamp do comando expirado ou futuro")
    # Aceita comandos do braço de versões anteriores da estação.
    if name == "arm" and "joints" not in payload:
        name = "arm_joint" if "joint" in payload else "arm_preset"
    return command_arguments(name, payload), ts


@dataclass(frozen=True)
class ManifestItem:
    tag: int
    artifact: str | None
    name: str | None
    detection_points: float | None
    discharge_points: float | None
    autonomy_bonus: float | None
    removed: bool


@dataclass(frozen=True)
class Arena:
    round: int | str
    round_id: int | str
    active: str
    run: str
    elapsed_ms: int
    t_ref: int
    ts: int
    time_limit_ms: int
    points: int | float
    void: bool
    manifest: tuple[ManifestItem, ...]

    @classmethod
    def decode(cls, raw):
        return cls.from_payload(object_json(raw))

    @classmethod
    def from_payload(cls, data):
        if any(type(data[key]) not in (int, str) for key in ("round", "round_id")):
            raise ValueError("identificador da rodada inválido")
        if not isinstance(data["active"], str) or type(data["void"]) is not bool:
            raise ValueError("equipe ativa ou anulação da rodada inválida")
        enum(data["run"], RUN_STATES)
        points = data["points"]
        number(points)
        manifest = data["manifest"]
        if not isinstance(manifest, list):
            raise ValueError("manifest deve ser um array")
        entries = []
        for row in manifest:
            if not isinstance(row, dict):
                raise ValueError("objeto de manifesto inválido")
            tag = tag_id(row["tag"])
            artifact = enum(row.get("artifact"), (None, *ARTIFACTS))
            name = row.get("artifact_name")
            if name is not None and not isinstance(name, str):
                raise ValueError("nome no manifesto inválido")
            scores = [number(row[key]) if row.get(key) is not None else None
                      for key in ("detected", "unloaded", "bonus")]
            entries.append(ManifestItem(tag, artifact, name, *scores, row.get("removed") is not None))
        if len({entry.tag for entry in entries}) != len(entries):
            raise ValueError("tags duplicadas no manifesto")
        return cls(data["round"], data["round_id"], data["active"], data["run"],
                   *(timestamp(data[key]) for key in ("elapsed_ms", "t_ref", "ts", "time_limit_ms")),
                   points, data["void"], tuple(entries))

    def elapsed(self, now_ms):
        delta = max(0, now_ms - self.t_ref) if self.run == "RUNNING" else 0
        return min(self.time_limit_ms, self.elapsed_ms + delta)

    def running(self, now_ms):
        return (self.active == TEAM and self.run == "RUNNING" and not self.void
                and self.elapsed(now_ms) < self.time_limit_ms)

    def permits(self, tag, artifact):
        if tag is None:
            return True
        return all(item.tag != tag or (not item.removed and item.artifact in (None, artifact))
                   for item in self.manifest)
