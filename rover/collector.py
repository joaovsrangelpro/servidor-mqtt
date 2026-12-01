"""Controle das juntas em ângulos lógicos e sequência do mecanismo."""
from collections import deque
from rover.config import JOINTS, number
from rover.drive import ServoDriver, clamp


class Collector:
    def __init__(self, settings, driver: ServoDriver):
        self.cfg = settings
        self.driver = driver
        self.position = {name: j.initial for name, j in settings.joints.items()}
        self.goal = self.position.copy()
        self.queue = deque()
        self.enabled = False
        self.stage = "HOME"
        self.sent = False

    def set_plan(self, stage, steps):
        # Verify the continuous straight-line path before starting every step.
        origin = self.position
        plan = []
        for step in steps:
            target = origin | step
            for name in target:
                joint = self.cfg.joints[name]
                number(target[name], joint.minimum, joint.maximum)
            self.check_path(origin, target)
            plan.append(target)
            origin = target
        self.queue = deque(plan)
        self.goal = self.queue.popleft()
        self.stage = stage

    def check_path(self, origin, target):
        for region in self.cfg.forbidden:
            start, end = 0., 1.
            for name, (low, high) in region.items():
                delta = target[name] - origin[name]
                if not delta:
                    if not low <= origin[name] <= high:
                        start, end = 1., 0.
                    continue
                a, b = sorted(((low - origin[name]) / delta, (high - origin[name]) / delta))
                start, end = max(start, a), min(end, b)
            if start <= end:
                raise ValueError("trajetória das juntas cruza região proibida")

    def preset(self, name):
        self.set_plan(name, (self.cfg.presets[name],))

    def capture(self):
        self.set_plan("SWEEP", (self.cfg.presets["COLLECT"], *self.cfg.sweep))

    def safe(self):
        self.set_plan("SAFE", ({name: joint.safe for name, joint in self.cfg.joints.items()},))

    def manual(self, values):
        if not values or not values.keys() <= set(JOINTS):
            raise ValueError("juntas inválidas")
        self.set_plan("MANUAL", (values,))

    def hold(self):
        self.enabled = False
        self.goal = self.position.copy()
        self.queue.clear()
        self.sent = False
        self.stage = "HOLD"

    def rearm(self):
        self.enabled = True

    @property
    def done(self):
        return self.sent and not self.queue and self.position == self.goal

    @property
    def moving(self):
        return self.enabled and (not self.sent or self.position != self.goal or bool(self.queue))

    def tick(self, now, dt):
        if not self.moving:
            return
        delta = {name: self.goal[name] - self.position[name] for name in JOINTS}
        duration = max(abs(d) / self.cfg.joints[n].speed for n, d in delta.items())
        fraction = min(1, dt / duration) if duration else 1
        proposed = self.goal.copy() if fraction == 1 else {
            name: self.position[name] + d * fraction for name, d in delta.items()}
        physical = [0.] * len(JOINTS)
        for name, joint in self.cfg.joints.items():
            physical[joint.channel] = joint.physical(proposed[name])
        self.driver.position(tuple(physical), now)
        self.position, self.sent = proposed, True
        if fraction == 1 and self.queue:
            self.goal = self.queue.popleft()
