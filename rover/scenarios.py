"""Cenários determinísticos exercitam MQTT e o mesmo agente do rover."""
import json

from rover.agent import Agent
from rover.config import TEAM, load
from rover.contract import PREFIX, decode_telemetry
from rover.mqtt import MemoryBroker, MemoryClient, agent_bus, publish_command, publish_sim_arena, station_bus
from rover.sim import SimBoard, SimScene


def round_packet(ts, active=True, round_id=1):
    return {"round": 1, "round_id": round_id, "active": TEAM, "run": "RUNNING" if active else "PAUSED",
            "elapsed_ms": 0, "t_ref": ts, "ts": ts, "time_limit_ms": 180_000, "points": 0, "void": False,
            "manifest": [{"tag": 11, "artifact": "cilindro", "artifact_name": "Cilindro da simulação",
                          "detected": None, "unloaded": None, "bonus": None, "removed": None}]}


class Scenario:
    def __init__(self, path="config/simulation.json"):
        self.cfg = load(path, "SIMULATION")
        self.now = 0.
        self.epoch = 1_700_000_000_000
        self.broker = MemoryBroker(lambda: self.now)
        self.agent_bus = agent_bus(lambda *args: MemoryClient(self.broker, *args))
        self.station_bus = station_bus(lambda *args: MemoryClient(self.broker, *args))
        self.board, self.scene = SimBoard(self.cfg), SimScene()
        self.agent = Agent(self.cfg, self.board, self.agent_bus, self.scene,
                           clock=lambda: self.now, wall_clock=lambda: self.timestamp)
        self.phases, self.states = [], []
        self.round()

    @property
    def timestamp(self):
        return self.epoch + round(self.now * 1000)

    def round(self, active=True, round_id=1):
        publish_sim_arena(self.broker, round_packet(self.timestamp, active, round_id))

    def step(self, count=1):
        for _ in range(count):
            self.now += 1 / self.cfg.control_hz
            self.agent.tick(self.now)
            phase = self.agent.mission.phase
            if not self.phases or self.phases[-1] != phase:
                self.phases.append(phase)
            _, _, packets = self.station_bus.inbox.poll()
            self.states.extend(decode_telemetry("state", p.payload)["state"]
                               for p in packets if p.topic == PREFIX + "state")

    def send(self, name, **payload):
        publish_command(self.station_bus, name, payload, clock=lambda: self.timestamp)

    def arm(self):
        self.agent.events.put("rearm")
        self.step()
        assert self.agent.armed and self.board.session

    def zero(self):
        assert not any(self.board.pwm)


def mission_scenario():
    sim = Scenario()
    sim.step()
    sim.zero()
    sim.arm()
    for _ in range(12):
        sim.send("vel", linear=.45, angular=0.)
        sim.step()
    assert sim.agent.drive.pose.x > .01
    sim.send("vel", linear=0., angular=0.)
    sim.step()
    sim.send("mode", mode="AUTONOMO")
    for _ in range(2200):
        sim.step()
        if sim.agent.mission.completed:
            break
    assert sim.agent.mission.completed == 1, (sim.phases, sim.agent.fault)
    assert sim.scene.delivered and sim.agent.mission_tags == {11: "COLETADA"}
    return {"scenario": "missao", "steps": sim.phases, "states": sim.states, "elapsed_s": round(sim.now, 3)}


def faults_scenario():
    sim = Scenario()
    sim.step()
    sim.arm()
    sent = sim.now
    sim.send("vel", linear=.5, angular=0.)
    sim.step()
    assert any(sim.board.pwm)
    for _ in range(30):
        sim.step()
        if not any(sim.board.pwm):
            break
    dt = round((sim.now - sent) * 1000)
    assert dt <= 500 and not sim.agent.armed
    sim.arm()
    sim.send("vel", linear=.5, angular=0.)
    sim.step()
    sim.agent_bus.close(abrupt=True)
    sim.step()
    sim.zero()
    assert not sim.agent.armed
    sim.agent_bus.connect()
    sim.step()
    assert not sim.agent.armed
    sim.arm()
    sim.send("vel", linear=.5, angular=0.)
    sim.step()
    sim.board.connected = False
    sim.step(12)
    sim.zero()
    assert not sim.agent.armed
    sim.board.connected = True
    sim.step(16)
    assert not sim.agent.armed
    sim.arm()
    sim.send("vel", linear=.5, angular=0.)
    sim.step()
    sim.send("stop")
    sim.step()
    sim.zero()
    assert not sim.agent.armed
    return {"scenario": "falhas", "deadman_ms": dt, "mqtt": "parou", "serial": "parou", "stop": "parou"}


if __name__ == "__main__":
    for scenario in (mission_scenario, faults_scenario):
        print(json.dumps(scenario(), ensure_ascii=False))
