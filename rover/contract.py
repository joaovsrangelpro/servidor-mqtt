"""Interface externa provisória, baseada no briefing ENG4061."""
from dataclasses import dataclass
import time

from rover.config import ARTIFACTS, JOINTS, PRESETS, TEAM, integer, number, strict_json

PREFIX = f"rover/{TEAM}/"
ARENA_TOPIC = "arena/state"
STATES = ("IDLE", "BUSCA", "NAVEGACAO", "BUSCA_ARTEFATO", "ARTEFATO_ENCONTRADO", "COLETA")
MODES = ("MANUAL", "AUTONOMO")
TELEMETRY = {
    "status": (1, True), "state": (1, True), "mode": (1, True),
    "battery": (0, False), "detection": (1, False), "mission": (1, True)
}
COMMAND_QOS = {"vel": 0, "stop": 1, "mode": 1, "arm": 1, "gripper": 1}
TEXT_TOPICS = {"status", "state", "mode"}


def epoch_ms():
    return time.time_ns() // 1_000_000


def object_json(raw):
    if len(raw) > 65536:
        raise ValueError("payload excede limite")
    value = strict_json(raw)
    if not isinstance(value, dict):
        raise ValueError("objeto JSON esperado")
    return value


def command(name, raw, now_ms):
    if name not in COMMAND_QOS:
        raise ValueError("comando desconhecido")
    payload = {} if not raw and name == "stop" else object_json(raw)
    if name != "stop" and "ts" in payload:
        timestamp = integer(payload["ts"], 0, 2**53)
        if not -100 <= now_ms - timestamp <= (350 if name == "vel" else 2500):
            raise ValueError("timestamp do comando expirado ou futuro")
    if name == "vel":
        return number(payload["linear"], -1, 1), number(payload["angular"], -1, 1)
    if name == "mode":
        if payload["mode"] not in MODES:
            raise ValueError("modo inválido")
        return payload["mode"]
    if name == "arm":
        if "preset" in payload:
            if payload["preset"] not in PRESETS or {"joint", "angle"} & payload.keys():
                raise ValueError("preset inválido")
            return payload["preset"]
        if payload["joint"] not in JOINTS:
            raise ValueError("junta inválida")
        return {payload["joint"]: number(payload["angle"], 0, 180)}
    if name == "gripper":
        if payload["action"] not in ("open", "close"):
            raise ValueError("ação de coleta inválida")
        return "RELEASE" if payload["action"] == "open" else "COLLECT"
    return None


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
    active: bool
    run: bool
    elapsed_ms: int
    t_ref: int
    ts: int
    time_limit_ms: int
    points: dict | int | float
    void: tuple[int, ...]
    manifest: tuple[ManifestItem, ...]

    @classmethod
    def decode(cls, raw):
        data = object_json(raw)
        if any(type(data[key]) not in (int, str) for key in ("round", "round_id")):
            raise ValueError("identificador da rodada inválido")
        if type(data["active"]) is not bool or type(data["run"]) is not bool:
            raise ValueError("active e run devem ser booleanos")
        points = data.get("points", {})
        if type(points) not in (float, int, dict):
            raise ValueError("pontuação inválida")
        if not isinstance(points, dict):
            number(points)
        blocked = data.get("void", [])
        manifest = data.get("manifest", [])
        if not isinstance(blocked, list) or not isinstance(manifest, (list, dict)):
            raise ValueError("manifesto ou exclusões inválidas")
        if isinstance(manifest, dict):
            manifest = [row | {"tag": int(tag)} for tag, row in manifest.items()]
        void = tuple(integer(tag, 0, 1_000_000) for tag in blocked)
        entries = []
        for row in manifest:
            tag = integer(row["tag"], 0, 1_000_000)
            if row.get("artifact") not in (None, *ARTIFACTS) or type(row.get("removed", False)) is not bool:
                raise ValueError("artefato no manifesto inválido")
            if row.get("name") is not None and not isinstance(row["name"], str):
                raise ValueError("nome no manifesto inválido")
            scores = [number(row[key]) if row.get(key) is not None else None
                      for key in ("detection_points", "discharge_points", "autonomy_bonus")]
            entries.append(ManifestItem(tag, row.get("artifact"), row.get("name"), *scores,
                                        row.get("removed", False) or tag in void))
        if len({entry.tag for entry in entries}) != len(entries):
            raise ValueError("tags duplicadas no manifesto")
        return cls(data["round"], data["round_id"], data["active"], data["run"],
                   *(integer(data[key], 0, 2**53) for key in ("elapsed_ms", "t_ref", "ts", "time_limit_ms")),
                   points, void, tuple(entries))

    def elapsed(self, now_ms):
        delta = max(0, now_ms - (self.t_ref or self.ts)) if self.active and self.run else 0
        return min(self.time_limit_ms, self.elapsed_ms + delta)

    def running(self, now_ms):
        return self.active and self.run and self.elapsed(now_ms) < self.time_limit_ms

    def permits(self, tag, artifact):
        if tag is None:
            return True
        return tag not in self.void and all(item.tag != tag or
                  (not item.removed and item.artifact in (None, artifact)) for item in self.manifest)
