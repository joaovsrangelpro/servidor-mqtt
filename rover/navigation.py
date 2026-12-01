"""Planejamento reativo, aproximação visual e sequência de missão."""
from dataclasses import replace
import math

from rover.drive import clamp, wrap

PROTECTED_PHASES = frozenset(("TRANSIT", "ALIGN", "APPROACH", "RETURN"))
STATE_BY_PHASE = {
    "IDLE": "IDLE", "SEARCH": "BUSCA", "TRANSIT": "NAVEGACAO", "ALIGN": "BUSCA_ARTEFATO",
    "APPROACH": "BUSCA_ARTEFATO", "IDENTIFIED": "ARTEFATO_ENCONTRADO",
    "READY": "COLETA", "SWEEP": "COLETA", "CONFIRM": "COLETA", "TRANSPORT": "COLETA",
    "RETURN": "NAVEGACAO", "RELEASE": "COLETA", "HOME": "COLETA",
}


class Mission:
    def __init__(self, config, collector, detection, collected):
        self.cfg, self.collector = config, collector
        self.on_detection, self.on_collected = detection, collected
        self.phase, self.since = "IDLE", 0.
        self.target = None
        self.carrying = False
        self.excluded_tags = set()
        self.reported = set()
        self.completed = 0
        self.confirmed = False
        self.waypoint_index = 0
        self.scan_started = None

    @property
    def state(self):
        return STATE_BY_PHASE[self.phase]

    @property
    def protected(self):
        return self.phase in PROTECTED_PHASES

    def enter(self, phase, now):
        self.phase, self.since = phase, now

    def reset(self, now, new_round=False):
        self.enter("IDLE", now)
        self.target = None
        self.confirmed = False
        if new_round:
            self.excluded_tags.clear()
            self.reported.clear()
            self.waypoint_index = 0
        self.scan_started = None

    def report(self, obj):
        key = ("tag", obj.tag) if obj.tag is not None else ("track", obj.track)
        if key not in self.reported:
            self.on_detection(obj)
            self.reported.add(key)

    def eligible(self, observations, arena):
        return [obj for obj in observations if obj.tag not in self.excluded_tags
                and (arena is None or arena.permits(obj.tag, obj.artifact))]

    def avoid(self, distance):
        return distance is not None and distance <= self.cfg["obstacle_m"]

    def steer(self, angle, limit=1):
        return clamp(2 * angle, limit)

    def waypoint(self, pose, distance, destination):
        dx, dy = destination[0] - pose.x, destination[1] - pose.y
        if math.hypot(dx, dy) <= self.cfg["waypoint_m"]:
            return None
        error = wrap(math.atan2(dy, dx) - pose.yaw)
        if abs(error) > .25 or self.avoid(distance):
            return 0., self.steer(error) if abs(error) > .25 else self.cfg["search_turn"]
        if distance is None:
            return 0., 0.
        return min(self.cfg["cruise"], max(.12, math.hypot(dx, dy))), self.steer(error)

    def explore(self, now, pose, distance):
        route = self.cfg["explore_xy"]
        if self.scan_started is not None and now - self.scan_started >= 3:
            self.waypoint_index = (self.waypoint_index + 1) % len(route)
            self.scan_started = None
        demand = self.waypoint(pose, distance, route[self.waypoint_index])
        if demand is not None:
            return demand
        if self.scan_started is None:
            self.scan_started = now
        return 0., self.cfg["search_turn"]

    def tick(self, now, pose, view, sample, arena):
        phase = self.phase
        if phase != "IDLE" and now - self.since > self.cfg["phase_timeout_s"]:
            raise OSError("tempo limite da fase autônoma")
        distance = sample.distance
        if phase == "IDLE":
            self.enter("RETURN" if self.carrying else "SEARCH", now)
        elif phase == "SEARCH":
            candidates = self.eligible(view.objects, arena)
            if candidates:
                self.target = max(candidates, key=lambda obj: (obj.confidence, -abs(obj.bearing)))
                self.last_target = now
                self.enter("TRANSIT", now)
            else:
                return self.explore(now, pose, distance)
        elif phase in ("TRANSIT", "ALIGN", "APPROACH"):
            matches = [o for o in self.eligible(view.objects, arena)
                       if (self.target.tag is not None and o.tag == self.target.tag)
                       or (self.target.track == o.track and
                           (self.target.tag is None or o.tag is None))]
            if not matches:
                if now - self.last_target >= self.cfg["target_timeout_s"]:
                    self.enter("SEARCH", now)
                return 0., 0.
            obj = matches[0]
            if self.target.tag is not None and obj.tag is None:
                obj = replace(obj, tag=self.target.tag)
            self.target, self.last_target = obj, now
            error = obj.bearing
            range_ = obj.distance
            if range_ is None and abs(error) <= self.cfg["align_rad"]:
                range_ = distance
            if self.avoid(distance):
                return 0., self.cfg["search_turn"]
            if phase == "TRANSIT" and (range_ is None or range_ <= self.cfg["collect_m"] * 3):
                self.enter("ALIGN", now)
            elif phase == "ALIGN" and abs(error) <= self.cfg["align_rad"]:
                self.enter("APPROACH", now)
            elif phase == "APPROACH" and abs(error) > self.cfg["align_rad"] * 2:
                self.enter("ALIGN", now)
            elif phase == "APPROACH" and range_ is not None and range_ <= self.cfg["collect_m"]:
                self.report(obj)
                self.enter("IDENTIFIED", now)
            else:
                limit = self.cfg["bearing_limit_rad"]
                if phase == "ALIGN" or distance is None or abs(error) > limit:
                    return 0., self.steer(error)
                speed = self.cfg["cruise"] if phase == "TRANSIT" else .20
                return speed, self.steer(error)
        elif phase == "IDENTIFIED":
            self.collector.preset("READY")
            self.enter("READY", now)
        elif phase == "READY" and self.collector.done:
            self.collector.capture()
            self.enter("SWEEP", now)
        elif phase == "SWEEP" and self.collector.done:
            self.confirmed = False
            self.enter("CONFIRM", now)
        elif phase == "CONFIRM" and (sample.captured is True or self.confirmed):
            self.carrying = True
            if self.target.tag is not None:
                self.excluded_tags.add(self.target.tag)
            self.on_collected(self.target)
            self.collector.preset("TRANSPORT")
            self.enter("TRANSPORT", now)
        elif phase == "TRANSPORT" and self.collector.done:
            self.enter("RETURN", now)
        elif phase == "RETURN":
            motion = self.waypoint(pose, distance, self.cfg["drop_xy"])
            if motion is not None:
                return motion
            self.collector.preset("RELEASE")
            self.enter("RELEASE", now)
        elif phase == "RELEASE" and self.collector.done:
            self.carrying = False
            self.collector.preset("HOME")
            self.enter("HOME", now)
        elif phase == "HOME" and self.collector.done:
            self.completed += 1
            self.enter("SEARCH", now)
        return 0., 0.
