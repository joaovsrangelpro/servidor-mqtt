"""Controle de rodas, odometria e contratos de hardware."""
from dataclasses import dataclass
import math
from typing import Protocol

from rover.config import DriveConfig, number
from rover.wire import BoardClient, SensorSample


class MotorDriver(Protocol):
    def command(self, pwm: tuple[float, ...], now: float, ttl_ms: int | None = None) -> None: ...


class ServoDriver(Protocol):
    def position(self, degrees: tuple[float, ...], now: float) -> None: ...


class WheelEncoder(Protocol):
    def ticks(self, sample: SensorSample) -> tuple[int, ...]: ...


class BatteryMonitor(Protocol):
    def battery(self, sample: SensorSample) -> tuple[float, float, float]: ...


class DistanceSensor(Protocol):
    def distance(self, sample: SensorSample) -> float | None: ...


class EmergencyStop(Protocol):
    def stop(self, now: float, emergency: bool = True) -> None: ...


class BoardHardware:
    """Adaptador dos periféricos servidos pelo ESP32, físico ou simulado."""
    def __init__(self, client: BoardClient):
        self.client = client

    def command(self, pwm, now, ttl_ms=None):
        fields = tuple(f"{p:.5f}" for p in pwm)
        if ttl_ms is not None:
            fields += (str(ttl_ms),)
        self.client.call("SET_MOTOR_SPEED", now, *fields)

    def position(self, degrees, now):
        self.client.call("SET_COLLECTOR_POSITION", now, *(f"{v:.3f}" for v in degrees))

    def ticks(self, sample):
        return sample.ticks

    def battery(self, sample):
        return sample.volts, sample.percent, sample.amps

    def distance(self, sample):
        return sample.distance

    def stop(self, now, emergency=True):
        self.client.stop(now, emergency)


def clamp(value, limit=1.0):
    return max(-limit, min(limit, value))


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


@dataclass
class Pose:
    x: float = 0.
    y: float = 0.
    yaw: float = 0.


class PID:
    def __init__(self, cfg):
        self.cfg = cfg
        self.integral = 0.
        self.previous = None

    def compute(self, target, measured, dt):
        c = self.cfg
        if abs(target) < 1e-6:
            self.integral, self.previous = 0., None
            return 0.
        error = target - measured
        differential = 0. if self.previous is None else (error - self.previous) / dt
        self.previous = error
        integral = self.integral + error * dt
        value = target / c.wheel_max + c.kp * error + c.ki * integral + c.kd * differential
        if abs(value) <= c.pwm_max or value * error < 0:
            self.integral = integral if c.ki else 0.
        return clamp(value, c.pwm_max)


class Drive:
    def __init__(self, cfg: DriveConfig):
        self.cfg = cfg
        self.pose = Pose()
        self.previous = None
        self.target = [0.] * len(cfg.channels)
        self.speed = self.target.copy()
        self.stall = self.target.copy()
        self.pid = [PID(cfg) for _ in cfg.channels]

    def wheel_targets(self, linear, angular):
        c = self.cfg
        v = number(linear, -1, 1) * c.max_linear
        w = number(angular, -1, 1) * c.max_angular
        demands = [v + side * w * c.track / 2 for side in c.channels]
        divisor = max(1, max(map(abs, demands)) / c.wheel_max)
        return [v / divisor for v in demands]

    def observe(self, ticks, dt):
        if len(ticks) != len(self.target) or dt <= 0:
            raise ValueError("amostra inválida de encoder")
        before = self.previous
        self.previous = ticks
        if before is None:
            return
        c = self.cfg
        deltas = [((new - old + 2**31) % 2**32 - 2**31) * c.metres_per_tick
                  for new, old in zip(ticks, before)]
        if any(abs(d) > c.wheel_max * dt * 2 + c.metres_per_tick * 2 for d in deltas):
            raise OSError("salto incompatível nos encoders")
        self.speed[:] = [v / dt for v in deltas]
        left, right = (sum(d for d, s in zip(deltas, c.channels) if s == side) / c.channels.count(side)
                       for side in (-1, 1))
        advance = (right + left) / 2
        turn = (right - left) / c.track
        midpoint = self.pose.yaw + turn / 2
        self.pose.x += advance * math.cos(midpoint)
        self.pose.y += advance * math.sin(midpoint)
        self.pose.yaw = wrap(self.pose.yaw + turn)

    def control(self, linear, angular, dt):
        demand = self.wheel_targets(linear, angular)
        for i, value in enumerate(demand):
            previous = self.target[i]
            self.target[i] += clamp(value - previous, self.cfg.accel * dt)
            if abs(self.target[i]) > self.cfg.wheel_max * .2 and abs(self.speed[i]) < abs(self.target[i]) * .1:
                self.stall[i] += dt
            else:
                self.stall[i] = 0.
            if self.stall[i] >= self.cfg.stall_seconds:
                raise OSError("perda de feedback ou bloqueio de roda")
        return tuple(pid.compute(target, measured, dt)
                     for pid, target, measured in zip(self.pid, self.target, self.speed))

    def reset(self):
        self.previous = None
        self.speed[:] = [0.] * len(self.speed)
        self.reset_control()

    def reset_control(self):
        self.target[:] = [0.] * len(self.target)
        self.stall[:] = self.target
        self.pid = [PID(self.cfg) for _ in self.target]
