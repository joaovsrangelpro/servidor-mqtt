"""Configuração validada antes da abertura de dispositivos."""
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

JOINTS = ("pa", "avanco", "elevacao")
PRESETS = ("HOME", "READY", "COLLECT", "TRANSPORT", "RELEASE")
ARTIFACTS = ("hiperboloide", "argola_pequena", "argola_grande", "cilindro", "exotico")
TEAM = "rover03"


def number(value, low=-math.inf, high=math.inf):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError("valor numérico fora dos limites")
    return float(value)


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("inteiro fora dos limites")
    return value


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("texto obrigatório")
    return value


def strict_json(raw):
    def reject_constant(_):
        raise ValueError("constante numérica inválida")

    def finite_float(value):
        return number(float(value))

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("chave JSON duplicada")
        return result

    return json.loads(raw, parse_constant=reject_constant, parse_float=finite_float, object_pairs_hook=unique)


@dataclass(frozen=True)
class DriveConfig:
    radius: float
    track: float
    gear_ratio: float
    encoder_cpr: int
    max_linear: float
    max_angular: float
    wheel_max: float
    accel: float
    pwm_max: float
    kp: float
    ki: float
    kd: float
    stall_seconds: float
    channels: tuple[int, ...]

    @property
    def metres_per_tick(self):
        return math.tau * self.radius / (self.gear_ratio * self.encoder_cpr)


@dataclass(frozen=True)
class Joint:
    channel: int
    minimum: float
    maximum: float
    initial: float
    safe: float
    speed: float
    inverted: bool

    def physical(self, logical):
        number(logical, self.minimum, self.maximum)
        return self.minimum + self.maximum - logical if self.inverted else logical


@dataclass(frozen=True)
class Settings:
    mode: str
    drive: DriveConfig
    joints: dict
    presets: dict
    sweep: tuple[dict, ...]
    forbidden: tuple[dict, ...]
    control_hz: int
    serial: dict
    navigation: dict
    vision: dict
    hardware: dict


def load(path, expected_mode=None):
    try:
        raw = strict_json(Path(path).read_bytes())
        settings = validate(raw)
        if expected_mode and settings.mode != expected_mode:
            raise ValueError("modo incompatível com a configuração")
        return settings
    except (OSError, TypeError, KeyError, ValueError, OverflowError) as exc:
        raise ValueError(f"configuração {path}: {exc}") from exc


def validate(raw):
    mode = raw["mode"]
    if mode not in ("SIMULATION", "HARDWARE"):
        raise ValueError("mode deve ser SIMULATION ou HARDWARE")
    hardware = raw.get("hardware", {})
    if mode == "HARDWARE" and (hardware.get("confirmed") is not True or raw.get("simulated_values") is not False):
        raise ValueError("perfil físico precisa de parâmetros validados e confirmação explícita")
    d = raw["drive"]
    channels = tuple(d["channels"])
    if len(channels) not in (2, 4) or set(channels) != {-1, 1} or any(type(v) is not int for v in channels):
        raise ValueError("channels deve mapear 2 ou 4 motores para -1 (esquerda) e +1 (direita)")
    drive = DriveConfig(
        number(d["wheel_radius_m"], .001, 1), number(d["track_m"], .01, 5),
        number(d["gear_ratio"], 1, 10000), integer(d["encoder_cpr"], 1, 1_000_000),
        number(d["max_linear_mps"], .01, 5), number(d["max_angular_radps"], .01, 15),
        number(d["max_wheel_mps"], .01, 5), number(d["accel_mps2"], .01, 20),
        number(d["pwm_max"], .01, 1), *(number(d[k], 0, 100) for k in ("kp", "ki", "kd")),
        number(d["stall_s"], .1, 5), channels,
    )
    if set(raw["joints"]) != set(JOINTS):
        raise ValueError("configure as três juntas da coleta")
    joints = {}
    for name, joint in raw["joints"].items():
        if type(joint["inverted"]) is not bool:
            raise ValueError("inversão de junta deve ser booleana")
        lo = number(joint["min"], 0, 179)
        hi = number(joint["max"], lo + 1, 180)
        joints[name] = Joint(integer(joint["channel"], 0, 2), lo, hi,
                             number(joint["initial"], lo, hi), number(joint["safe"], lo, hi),
                             number(joint["speed_deg_s"], 1, 360), joint["inverted"])
    if len({j.channel for j in joints.values()}) != len(JOINTS):
        raise ValueError("canais de servo devem ser distintos")

    def position(values, complete):
        if not values or not set(values) <= set(joints) or complete and set(values) != set(joints):
            raise ValueError("posição com juntas inválidas")
        return {name: number(angle, joints[name].minimum, joints[name].maximum)
                for name, angle in values.items()}

    if set(raw["presets"]) != set(PRESETS):
        raise ValueError("presets obrigatórios ausentes")
    presets = {name: position(pose, True) for name, pose in raw["presets"].items()}
    sweep = tuple(position(pose, False) for pose in raw["sweep"])
    if not sweep:
        raise ValueError("sequência de varredura vazia")
    forbidden = []
    for region in raw["forbidden_joint_regions"]:
        if not region or not set(region) <= set(joints):
            raise ValueError("restrição de colisão inválida")
        forbidden.append({name: (number(lo, joints[name].minimum, joints[name].maximum),
                                 number(hi, lo, joints[name].maximum))
                          for name, (lo, hi) in region.items()})
    nav = raw["navigation"].copy()
    for key, bounds in {
        "obstacle_m": (.03, 5), "collect_m": (.08, 2), "align_rad": (.01, .5),
        "cruise": (.01, 1), "search_turn": (.01, 1), "target_timeout_s": (.1, 3),
        "waypoint_m": (.05, 1), "phase_timeout_s": (2, 300), "bearing_limit_rad": (.1, 1.57)
    }.items():
        nav[key] = number(nav[key], *bounds)
    if nav["collect_m"] <= nav["obstacle_m"]:
        raise ValueError("distância de coleta deve exceder limiar de obstáculo")
    nav["drop_xy"] = tuple(number(v, -100, 100) for v in nav["drop_xy"])
    if len(nav["drop_xy"]) != 2 or type(nav["require_round"]) is not bool:
        raise ValueError("configure destino e regra de rodada")
    nav["explore_xy"] = tuple(tuple(number(v, -100, 100) for v in xy) for xy in nav["explore_xy"])
    if not nav["explore_xy"] or any(len(xy) != 2 for xy in nav["explore_xy"]):
        raise ValueError("configure a rota de exploração")
    serial = raw["serial"].copy()
    serial["baud"] = integer(serial["baud"], 9600, 3_000_000)
    serial["timeout_s"] = number(serial["timeout_s"], .005, .06)
    vision = raw["vision"].copy()
    vision["confidence"] = number(vision["confidence"], .01, 1)
    vision["hfov_deg"] = number(vision["hfov_deg"], 10, 170)
    vision["stable_frames"] = integer(vision["stable_frames"], 1, 30)
    if not isinstance(vision["class_map"], dict) or any(
        not key or value not in ARTIFACTS for key, value in vision["class_map"].items()
    ):
        raise ValueError("mapeamento de classes externas inválido")
    if mode == "HARDWARE":
        for key in ("pi_model", "pi_os", "esp32_model", "motor_model", "driver_model",
                    "encoder_model", "battery_monitor", "distance_sensor", "camera_model"):
            text(hardware[key])
        text(serial["port"])
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", text(serial["profile"])):
            raise ValueError("identificador do perfil físico inválido")
        for key in ("weights", "calibration", "tag_family"):
            text(vision[key])
        for key in ("weights", "calibration"):
            if not Path(vision[key]).is_file():
                raise ValueError(f"arquivo de visão ausente ({key})")
        if not vision["class_map"]:
            raise ValueError("confirme o mapa de classes do modelo")
        number(vision["tag_size_m"], .005, 1)
        integer(vision["fps"], 1, 30)
        integer(vision["imgsz"], 160, 1280)
        source = vision["source"]
        if type(source) is int:
            integer(source, 0, 32)
        else:
            text(source)
            if "://" in source:
                address = urlsplit(source)
                if address.username or address.password:
                    raise ValueError("a URL da câmera deve estar livre de credenciais")
    return Settings(mode, drive, joints, presets, sweep, tuple(forbidden),
                    integer(raw["control_hz"], 20, 100), serial, nav, vision, hardware)


def mqtt_settings(allow_anonymous=False):
    host = os.getenv("MQTT_HOST", "127.0.0.1" if allow_anonymous else "").strip()
    if not host:
        raise ValueError("MQTT_HOST está vazio. Informe o endereço do broker MQTT no .env")
    transport = os.getenv("MQTT_TRANSPORT", "tcp")
    if transport not in ("tcp", "websockets"):
        raise ValueError("MQTT_TRANSPORT deve ser tcp ou websockets")
    port = integer(int(os.getenv("MQTT_PORT", "9001" if transport == "websockets" else "1883")), 1, 65535)
    password = os.getenv("MQTT_PASSWORD")
    if not password and (not allow_anonymous or host not in ("127.0.0.1", "localhost", "::1")):
        raise ValueError("MQTT_PASSWORD é obrigatória")
    return host, port, transport, password
