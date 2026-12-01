"""MQTT real via Paho e transporte em memória para testes determinísticos."""
from collections import deque
from dataclasses import dataclass
import logging
from threading import Lock
import time
from uuid import uuid4

from rover.config import TEAM
from rover.contract import (ARENA_QOS, ARENA_TOPIC, PREFIX, TELEMETRY, Arena, encode_command,
                            encode_telemetry, epoch_ms, json_payload)

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Packet:
    topic: str
    payload: bytes
    qos: int
    retain: bool
    received: float


class Inbox:
    def __init__(self, prioritize_commands=True):
        self.lock, self.messages = Lock(), deque(maxlen=128)
        self.prioritize_commands = prioritize_commands
        self.urgent = None
        self.online = False
        self.generation = 0

    def status(self, online):
        with self.lock:
            if self.online != online:
                self.generation += 1
                self.messages.clear()
                self.urgent = None
                self.online = online

    def receive(self, packet):
        with self.lock:
            if not self.prioritize_commands:
                self.messages.append(packet)
            elif packet.topic == PREFIX + "cmd/stop":
                if not packet.retain:
                    self.urgent = packet
            else:
                if packet.topic == PREFIX + "cmd/vel":
                    self.messages = deque((msg for msg in self.messages if msg.topic != packet.topic), maxlen=128)
                self.messages.append(packet)

    def poll(self):
        with self.lock:
            messages = list(self.messages)
            self.messages.clear()
            if self.urgent is not None:
                messages.insert(0, self.urgent)
                self.urgent = None
            return self.online, self.generation, messages


def matches(filter_, topic):
    return topic == filter_ or (filter_.endswith("/#") and topic.startswith(filter_[:-1]))


class MemoryBroker:
    def __init__(self, clock=time.monotonic):
        self.lock = Lock()
        self.clients = []
        self.retained = {}
        self.history = deque(maxlen=4096)
        self.clock = clock

    def publish(self, topic, payload, qos, retain, wait=False):
        with self.lock:
            packet = Packet(topic, payload, qos, False, self.clock())
            self.history.append((topic, payload, qos, retain))
            if retain:
                if payload:
                    self.retained[topic] = packet
                else:
                    self.retained.pop(topic, None)
            for client in self.clients:
                if client.inbox.online and any(matches(f, topic) for f, _ in client.filters):
                    client.inbox.receive(packet)
        return True


class MemoryClient:
    def __init__(self, broker, filters, will=None):
        self.broker, self.filters, self.will = broker, filters, will
        self.inbox = Inbox()
        self.connect()

    def connect(self):
        with self.broker.lock:
            if self not in self.broker.clients:
                self.broker.clients.append(self)
            self.inbox.status(True)
            for packet in self.broker.retained.values():
                if any(matches(f, packet.topic) for f, _ in self.filters):
                    self.inbox.receive(Packet(packet.topic, packet.payload, packet.qos, True, self.broker.clock()))

    def publish(self, topic, payload, qos, retain, wait=False):
        if not self.inbox.online:
            return False
        self.broker.publish(topic, payload, qos, retain)
        return True

    def close(self, abrupt=False):
        with self.broker.lock:
            was_online = self.inbox.online
            self.inbox.status(False)
            if self in self.broker.clients:
                self.broker.clients.remove(self)
        if abrupt and was_online and self.will:
            self.broker.publish(*self.will)


class PahoClient:
    def __init__(self, settings, filters, will=None, *, prioritize_commands=True):
        from paho.mqtt import client as mqtt

        host, port, transport, password = settings
        self.filters, self.inbox = filters, Inbox(prioritize_commands)
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"{TEAM}-{'pi' if will else 'gs'}-{uuid4().hex[:10]}",
                                  clean_session=True, transport=transport, reconnect_on_failure=True)
        if password:
            self.client.username_pw_set(TEAM, password)
        if will:
            self.client.will_set(*will)
        self.client.on_connect = self.on_connect
        self.client.on_subscribe = self.on_subscribe
        self.client.on_disconnect = self.on_disconnect
        self.client.on_connect_fail = self.on_connect_fail
        self.client.on_message = self.on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=8)
        self.client.max_queued_messages_set(64)
        self.client.connect_async(host, port, keepalive=3)
        self.client.loop_start()

    def on_connect(self, client, userdata, flags, reason, properties):
        if reason.is_failure:
            LOG.warning("event=mqtt_auth_or_connect_failed")
            return
        result, _ = client.subscribe(list(self.filters))
        if result != 0:
            LOG.warning("event=mqtt_subscribe_failed")
            client.disconnect()

    def on_subscribe(self, client, userdata, mid, reasons, properties):
        if any(reason.is_failure for reason in reasons):
            LOG.warning("event=mqtt_subscription_denied")
            return
        self.inbox.status(True)
        LOG.info("event=mqtt_connected")

    def on_connect_fail(self, client, userdata):
        LOG.warning("event=mqtt_unreachable")

    def on_disconnect(self, client, userdata, flags, reason, properties):
        self.inbox.status(False)
        LOG.warning("event=mqtt_disconnected")

    def on_message(self, client, userdata, message):
        self.inbox.receive(Packet(message.topic, message.payload, message.qos, message.retain, time.monotonic()))

    def publish(self, topic, payload, qos, retain, wait=False):
        if not self.inbox.online:
            return False
        info = self.client.publish(topic, payload, qos=qos, retain=retain)
        if info.rc:
            return False
        if wait:
            try:
                info.wait_for_publish(timeout=.5)
                return info.is_published()
            except RuntimeError:
                return False
        return True

    def close_abrupt(self):
        self.client.loop_stop()
        sock = self.client.socket()
        if sock is not None:
            sock.close()
        self.inbox.status(False)

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()
        self.inbox.status(False)


def agent_bus(factory):
    will = PREFIX + "status", encode_telemetry("status", "offline"), *TELEMETRY["status"]
    return factory(((PREFIX + "cmd/#", 1), (ARENA_TOPIC, ARENA_QOS)), will)


def station_bus(factory):
    filters = tuple((PREFIX + name, qos) for name, (qos, _) in TELEMETRY.items())
    return factory((*filters, (ARENA_TOPIC, ARENA_QOS)))


def monitor_packets(settings, stop):
    filters = tuple((PREFIX + name, 1) for name in TELEMETRY) + ((PREFIX + "cmd/#", 1),)
    client = PahoClient(settings, filters, prioritize_commands=False)
    try:
        while not stop.wait(.05):
            _, _, packets = client.inbox.poll()
            for packet in packets:
                retained = ", retida" if packet.retain else ""
                payload = packet.payload.decode("utf-8", errors="backslashreplace")
                print(f"{packet.topic} [QoS {packet.qos}{retained}] {payload!r}", flush=True)
    finally:
        client.close()


def publish_telemetry(bus, name, value, wait=False, *, clock=epoch_ms):
    payload = encode_telemetry(name, value, clock)
    return bus.publish(PREFIX + name, payload, *TELEMETRY[name], wait=wait)


def publish_command(bus, name, value, *, issued_ms=None, clock=epoch_ms):
    payload, qos = encode_command(name, value, issued_ms=issued_ms, clock=clock)
    return bus.publish(PREFIX + "cmd/" + name, payload, qos, False)


def publish_sim_arena(bus, value, wait=False):
    Arena.from_payload(value)
    return bus.publish(ARENA_TOPIC, json_payload(value), ARENA_QOS, True, wait=wait)
