from dataclasses import replace
import json
import logging
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from rover.agent import DEADMAN_S
from rover.calibration import analyze, suggest_pi
from rover.collector import Collector
from rover.config import JOINTS, load, mqtt_settings, strict_json, validate
from rover.contract import ARENA_TOPIC, PREFIX, Arena, decode_command
from rover.drive import BoardHardware, Drive
from rover.mqtt import Inbox, MemoryClient, Packet, monitor_packets
from rover.perception import Detection, Tag, Tracks, View, associate, bearing_for_x
from rover.scenarios import Scenario, faults_scenario, mission_scenario, round_packet
from rover.sim import MOTION_TIMEOUT
from rover.station import Station
from rover.video import WHIP_PATH, binary, camera_command, encoder_args, mediamtx_config, verify_h264, whip_target
from rover.wire import BoardClient, Frame


logging.getLogger("rover.agent").setLevel(logging.CRITICAL)


class ConfigurationTests(TestCase):
    def test_mqtt_reports_empty_host_and_preserves_local_default(self):
        with patch.dict(os.environ, {"MQTT_HOST": ""}, clear=True):
            with self.assertRaisesRegex(ValueError, "MQTT_HOST"):
                mqtt_settings(allow_anonymous=True)
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(mqtt_settings(allow_anonymous=True)[:3], ("127.0.0.1", 1883, "tcp"))

    def test_physical_profiles_fail_closed(self):
        with self.assertRaises(ValueError):
            load("config/hardware.example.json", "HARDWARE")
        with self.assertRaises(ValueError):
            load("config/simulation.json", "HARDWARE")

    def test_malformed_configurations(self):
        raw = strict_json(Path("config/simulation.json").read_bytes())
        with self.assertRaises(ValueError):
            validate(raw | {"control_hz": True})
        with self.assertRaises(ValueError):
            validate(raw | {"drive": raw["drive"] | {"channels": [1, 1, -1.0, -1]}})
        with self.assertRaises(ValueError):
            validate(raw | {"presets": raw["presets"] | {"HOME": {"pa": 14}}})

    def test_strict_json(self):
        for payload in (b'{"x":NaN}', b'{"x":1,"x":2}', b'{"x":Infinity}', b'{"x":1e999}'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                strict_json(payload)


class ContractTests(TestCase):
    def test_command_validation(self):
        self.assertEqual(decode_command("vel", b'{"linear":1,"angular":-1}', 0), ((1., -1.), None))
        self.assertEqual(decode_command("gripper", b'{"action":"open"}', 0), ("RELEASE", None))
        self.assertEqual(decode_command("arm", b'{"joint":"pa","angle":40}', 0), ({"pa": 40.}, None))
        self.assertEqual(decode_command("arm", b'{"preset":"HOME"}', 0), ("HOME", None))
        self.assertEqual(decode_command("stop", b"", 0), (None, None))
        for raw in (b'{"linear":true,"angular":0}', b'{"linear":1.1,"angular":0}',
                    b'{"linear":1,"angular":0,"ts":43}', b'{"linear":0,"angular":0,"ts":550}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                decode_command("vel", raw, 400)

    def test_arena_clock_and_manifest(self):
        data = round_packet(500)
        data.update(elapsed_ms=100, time_limit_ms=1000, manifest=[
            {"tag": 11, "artifact": "cilindro", "detected": 10, "unloaded": 20, "bonus": 5, "removed": None},
            {"tag": 13, "artifact": "argola_pequena", "removed": 0}])
        a = Arena.decode(json.dumps(data).encode())
        self.assertEqual(a.elapsed(650), 250)
        self.assertEqual(a.elapsed(10_000), 1000)
        self.assertEqual(replace(a, run="PAUSED").elapsed(650), 100)
        self.assertFalse(a.permits(13, "argola_pequena"))
        self.assertFalse(a.permits(11, "exotico"))
        self.assertEqual(a.manifest[0].autonomy_bonus, 5)

    def test_malformed_arena(self):
        data = round_packet(0)
        for change in ({"active": 1}, {"elapsed_ms": -1}, {"manifest": [{"tag": 7}, {"tag": 7}]},
                       {"void": []}, {"points": True}, {"run": True}, {"run": "ON"}, {"manifest": {}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                Arena.decode(json.dumps(data | change).encode())


class WireTests(TestCase):
    def test_framing_and_checksum(self):
        frame = Frame(1234, 10, "SET_VELOCITY", ("0.4", "-0.1"))
        raw = frame.encode()
        self.assertEqual(Frame.decode(raw), frame)
        for damaged in (raw[:-1], raw.replace(b"0.4", b"0.5"), b"a" * 257, raw.replace(b"|1", b"||1")):
            with self.subTest(damaged=damaged[:20]), self.assertRaises(ValueError):
                Frame.decode(damaged)

    def test_board_feedback_and_config_probe(self):
        sim = Scenario()
        board = sim.agent.board
        self.assertEqual(board.probe(0)[1], False)
        self.assertEqual(len(board.telemetry(0).ticks), 2)
        with self.assertRaises(OSError):
            BoardClient(sim.board, "wrong", 2).arm(0)
        self.assertFalse(sim.board.session)

    def test_replayed_commands_and_motion_lease(self):
        sim = Scenario()
        b = sim.agent.board
        b.arm(0)
        cmd = Frame(b.session, 100, "SET_MOTOR_SPEED", (".2", ".2"))
        self.assertEqual(sim.board.request(cmd, .01).op, "ACK")
        self.assertEqual(sim.board.request(cmd, .11).op, "ERR")
        h = Frame(b.session, 101, "HEARTBEAT")
        self.assertEqual(sim.board.request(h, .12).op, "ACK")
        sim.board.advance(.011 + MOTION_TIMEOUT)
        sim.zero()
        self.assertTrue(sim.board.session)
        sim.board.advance(.33)
        self.assertFalse(sim.board.session)
        self.assertEqual(sim.board.request(cmd, .34).op, "ERR")

    def test_servo_command_validation_atomic(self):
        sim = Scenario()
        b = sim.agent.board
        b.arm(0)
        before = sim.board.joints.copy()
        with self.assertRaises(OSError):
            b.call("SET_COLLECTOR_POSITION", .02, 100, 130, 180)
        self.assertEqual(sim.board.joints, before)
        with self.assertRaises(OSError):
            b.call("SET_SERVO_ANGLE", .02, 0.5, 90)


@skipUnless(shutil.which("c++"), "compilador C++ indisponível")
class FirmwareTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.bin = Path(cls.tmp.name, "native")
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-Ifirmware/esp32",
                        "firmware/esp32/protocol.cpp", "tests/native_board.cpp", "-o", str(cls.bin)], check=True)

    def interact(self, entries):
        payload = b"".join(str(now).encode() + b" " + (frame.encode() if isinstance(frame, Frame) else frame)
                           for now, frame in entries)
        result = subprocess.run([self.bin], input=payload, capture_output=True, timeout=5, check=True)
        return result.stdout.splitlines(keepends=True)

    def test_python_cpp_exchange_and_leases(self):
        set_pwm = Frame(531, 3, "SET_MOTOR_SPEED", ("0.2", "-0.25"))
        result = self.interact([
            (0, Frame(0, 1, "GET_STATUS")), (1, Frame(531, 2, "ARM", ("1234",))),
            (5, set_pwm), (15, b"TICK\n"), (100, set_pwm),
            (150, Frame(531, 4, "HEARTBEAT")), (186, b"TICK\n"), (350, b"TICK\n"),
            (351, Frame(531, 5, "HEARTBEAT")), (352, Frame(0, 6, "GET_TELEMETRY"))
        ])
        self.assertEqual(Frame.decode(result[0]).fields, ("native_test", "1", "0", "1234"))
        self.assertEqual(Frame.decode(result[1]).op, "ACK")
        self.assertTrue(result[3].startswith(b"1 0.2 -0.25"))
        self.assertEqual(Frame.decode(result[4]).op, "ERR")
        self.assertEqual(Frame.decode(result[5]).op, "ACK")
        self.assertTrue(result[6].startswith(b"1 0 0"))
        self.assertTrue(result[7].startswith(b"0 0 0"))
        self.assertEqual(Frame.decode(result[8]).op, "ERR")
        self.assertEqual(Frame.decode(result[9]).fields[-3:], ("0", "-14", "17"))

    def test_firmware_crc_interlock_and_servo(self):
        bad = Frame(99, 3, "SET_MOTOR_SPEED", ("0.5", "0.4")).encode().replace(b"0.5", b"0.6")
        result = self.interact([
            (0, Frame(99, 1, "ARM", ("1234",))), (1, bad),
            (3, Frame(99, 2, "SET_COLLECTOR_POSITION", ("50", "80", "101"))),
            (4, Frame(99, 3, "SET_COLLECTOR_POSITION", ("60", "90", "180"))),
            (5, b"TICK\n"), (6, b"INTERLOCK\n"),
            (7, Frame(100, 4, "ARM", ("1235",))), (8, Frame(0, 5, "EMERGENCY_STOP"))
        ])
        self.assertEqual(result[1], b"DROP\n")
        self.assertEqual(Frame.decode(result[2]).op, "ACK")
        self.assertEqual(Frame.decode(result[3]).op, "ERR")
        self.assertEqual(result[4], b"1 0 0 50 80 101\n")
        self.assertEqual(result[5], b"0 0 0 50 80 101\n")
        self.assertEqual(Frame.decode(result[6]).op, "ERR")
        self.assertEqual(Frame.decode(result[7]).op, "ACK")

    def test_firmware_velocity_pid_and_encoder_stall(self):
        moves = [(t, Frame(99, n, "SET_VELOCITY", ("0.8", "0.0")))
                 for n, t in enumerate(range(10, 401, 40), 2)]
        result = self.interact([(0, Frame(99, 1, "ARM", ("1234",))), moves[0],
                                (31, b"TICK\n"), *moves[1:], (410, b"TICK\n"),
                                (451, b"TICK\n")])
        self.assertGreater(float(result[2].split()[1]), 0)
        self.assertTrue(result[-1].startswith(b"0 0 0"))

    def test_firmware_honors_shorter_motion_duration(self):
        result = self.interact([
            (1, Frame(99, 1, "ARM", ("1234",))),
            (2, Frame(99, 2, "SET_MOTOR_SPEED", ("0.25", "0.25", "181"))),
            (3, Frame(99, 3, "SET_MOTOR_SPEED", ("0.25", "0.25", "25"))),
            (27, b"TICK\n"), (28, b"TICK\n")
        ])
        self.assertEqual(Frame.decode(result[1]).op, "ERR")
        self.assertEqual(Frame.decode(result[2]).op, "ACK")
        self.assertTrue(result[3].startswith(b"1 0.25 0.25"))
        self.assertTrue(result[4].startswith(b"1 0 0"))


class ControlTests(TestCase):
    def setUp(self):
        self.sim = Scenario()
        self.cfg = self.sim.cfg

    def test_kinematics_and_pid(self):
        d = Drive(self.cfg.drive)
        left, right = d.wheel_targets(0, 1)
        self.assertLess(left, 0)
        self.assertAlmostEqual(left, -right)
        self.assertAlmostEqual(max(d.wheel_targets(1, 1)), d.cfg.wheel_max)
        first = d.control(1, 0, .025)
        later = d.control(1, 0, .025)
        self.assertLess(first[0], later[0])
        self.assertLessEqual(max(later), d.cfg.pwm_max)

    def test_odometry_grouped_and_wrap(self):
        d = Drive(replace(self.cfg.drive, channels=(-1, -1, 1, 1)))
        d.observe((2**31-5, 0, 0, 0), .05)
        d.observe((-2**31+5, 10, 10, 10), .05)
        self.assertAlmostEqual(d.pose.x, 10 * d.cfg.metres_per_tick)
        self.assertAlmostEqual(d.pose.yaw, 0.)
        d.observe((-2**31+5, 10, 20, 20), .05)
        self.assertGreater(d.pose.yaw, 0)
        with self.assertRaises(OSError):
            d.observe((1234, 20, 20, 20), .05)

    def test_encoder_stall_disarms(self):
        self.sim.step()
        self.sim.arm()
        self.sim.board.stalled = True
        for _ in range(40):
            self.sim.send("vel", linear=.9, angular=0)
            self.sim.step()
        self.assertFalse(self.sim.agent.armed)
        self.sim.zero()

    def test_collector_bounds_inversion_and_sweep(self):
        cfg = self.cfg
        self.sim.agent.board.arm(0.)
        driver = BoardHardware(self.sim.agent.board)
        collector = Collector(cfg, driver)
        collector.rearm()
        with self.assertRaises(ValueError):
            collector.manual({"pa": 180})
        collector.capture()
        for n in range(1, 170):
            self.sim.agent.board.call("HEARTBEAT", n*.025)
            collector.tick(n*.025, .025)
        self.assertTrue(collector.done)
        for name in JOINTS:
            joint = cfg.joints[name]
            self.assertAlmostEqual(self.sim.board.joints[joint.channel], joint.physical(collector.position[name]))
        collector.hold()
        self.assertFalse(collector.moving)

    def test_collision_restriction_checks_segment(self):
        cfg = replace(self.cfg, forbidden=({"pa": (45., 55.)},))
        collector = Collector(cfg, self.sim.agent.io)
        with self.assertRaises(ValueError):
            collector.preset("READY")

    def test_calibration_math(self):
        result = analyze([{"channel": "0", "pwm": ".2", "seconds": "1", "ticks": "128",
                           "travel_m": ".25", "left_m": ".23", "right_m": ".27"}], .05, 2, .30)
        self.assertAlmostEqual(result["samples"][0]["encoder_cpr"], math.tau * .05 * 128 / .5)
        self.assertAlmostEqual(result["yaw_drift_rad"][0], .04 / .30)

    def test_pid_estimate_from_step_measurements(self):
        times = [n * .05 for n in range(16)]
        rows = [{"time_s": t, "pwm": .4, "speed_mps": .25 * (1-math.exp(-t/.12))} for t in times]
        result = suggest_pi(rows)
        self.assertAlmostEqual(result["tau_s"], .15)
        self.assertGreater(result["kp"], 0)
        self.assertGreater(result["ki"], result["kp"])
        with self.assertRaises(ValueError):
            suggest_pi(rows[:4])


class NavigationTests(TestCase):
    def test_association_stability_and_mapping(self):
        obj = Detection("cilindro_azul", .9, (.1, .1, .6, .6), "cilindro", 0.)
        tags = (Tag(11, (.3, .4), .7), Tag(22, (.9, .9), .8))
        self.assertEqual(associate(obj, tags).tag, 11)
        self.assertIsNone(associate(obj, tags + (Tag(33, (.4, .4)),)).tag)
        self.assertGreater(bearing_for_x(.2, 65), 0.)
        tracker = Tracks({"confidence": .6, "stable_frames": 2})
        self.assertFalse(tracker.update(View(0, (obj,), tags)).objects)
        tracked = tracker.update(View(.1, (obj, obj), tags)).objects
        self.assertEqual(len(tracked), 1)
        self.assertEqual(tracked[0].distance, .7)
        self.assertEqual(tracked[0].label, "cilindro_azul")

    def test_mission_scenario(self):
        r = mission_scenario()
        self.assertIn("RELEASE", r["steps"])
        self.assertEqual(r["steps"][-1], "SEARCH")
        self.assertEqual(set(r["states"]), {"IDLE", "BUSCA", "NAVEGACAO", "BUSCA_ARTEFATO",
                                            "ARTEFATO_ENCONTRADO", "COLETA"})

    def test_failure_scenario(self):
        r = faults_scenario()
        self.assertLessEqual(r["deadman_ms"], 500)
        self.assertGreaterEqual(r["deadman_ms"], round(DEADMAN_S*1000))

    def test_motor_lease_cannot_extend_stale_teleoperation_if_agent_stalls(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sent = sim.now
        sim.send("vel", linear=.5, angular=0.)
        sim.step(15)
        self.assertTrue(any(sim.board.pwm))
        self.assertTrue(sim.agent.armed)
        sim.board.advance(sent + .410)
        sim.zero()
        self.assertTrue(sim.board.session)

    def test_protected_phases_reject_manual_commands(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.send("mode", mode="AUTONOMO")
        sim.step(3)
        self.assertTrue(sim.agent.mission.protected)
        sim.send("mode", mode="MANUAL")
        sim.send("vel", linear=-1, angular=1)
        sim.step()
        self.assertEqual(sim.agent.mode, "AUTONOMO")
        self.assertEqual(sim.agent.motion, (0., 0.))

    def test_capture_requires_sensor_or_operator(self):
        sim = Scenario()
        sim.scene.capture_allowed = False
        sim.step()
        sim.arm()
        sim.send("mode", mode="AUTONOMO")
        for _ in range(1000):
            sim.step()
            if sim.agent.mission.phase == "CONFIRM":
                break
        self.assertEqual(sim.agent.mission.phase, "CONFIRM")
        sim.step(20)
        self.assertFalse(sim.agent.mission.carrying)
        self.assertNotEqual(sim.agent.mission_tags.get(11), "COLETADA")
        sim.agent.events.put("capture")
        sim.step()
        self.assertTrue(sim.agent.mission.carrying)

    def test_missing_target_returns_to_search(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.send("mode", mode="AUTONOMO")
        sim.step(15)
        sim.scene.occluded = True
        sim.step(30)
        self.assertEqual(sim.agent.mission.phase, "SEARCH")
        self.assertTrue(sim.agent.armed)

    def test_search_follows_exploration_waypoint(self):
        sim = Scenario()
        sim.scene.occluded = True
        sim.step()
        sim.arm()
        sim.send("mode", mode="AUTONOMO")
        sim.step(120)
        self.assertEqual(sim.agent.mission.phase, "SEARCH")
        self.assertGreater(sim.agent.drive.pose.x, .20)

    def test_round_pause_halts_and_removes_access_to_autonomy(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.send("mode", mode="AUTONOMO")
        sim.step(15)
        sim.round(active=False)
        sim.step()
        sim.zero()
        self.assertEqual(sim.agent.mode, "MANUAL")
        sim.step(16)
        sim.arm()
        sim.send("mode", mode="AUTONOMO")
        sim.step()
        self.assertEqual(sim.agent.mode, "MANUAL")


class MQTTStationTests(TestCase):
    def test_monitor_keeps_and_displays_consecutive_mqtt_commands(self):
        inbox = Inbox(prioritize_commands=False)
        for velocity in (b'{"linear":0.2}', b'{"linear":0.3}'):
            inbox.receive(Packet(PREFIX + "cmd/vel", velocity, 0, False, 1.))
        inbox.receive(Packet(PREFIX + "status", b"online", 1, True, 1.))
        close = Mock()
        client = SimpleNamespace(inbox=inbox, close=close)
        stop = Mock()
        stop.wait.side_effect = (False, True)
        with patch("rover.mqtt.PahoClient", return_value=client) as connect, patch("builtins.print") as output:
            monitor_packets(("127.0.0.1", 1883, "tcp", None), stop)
        self.assertIn((PREFIX + "cmd/#", 1), connect.call_args.args[1])
        self.assertEqual([call.args[0] for call in output.call_args_list], [
            f'{PREFIX}cmd/vel [QoS 0] \'{{"linear":0.2}}\'',
            f'{PREFIX}cmd/vel [QoS 0] \'{{"linear":0.3}}\'',
            f"{PREFIX}status [QoS 1, retida] 'online'",
        ])
        close.assert_called_once()

    def test_first_mqtt_connection_does_not_signal_a_lost_session(self):
        sim = Scenario()
        sim.agent_bus.close()
        sim.step()
        self.assertFalse(sim.agent.online)

        sim.agent_bus.connect()
        with patch.object(sim.agent, "halt", wraps=sim.agent.halt) as halt:
            sim.step()
        halt.assert_not_called()
        self.assertTrue(sim.agent.online)
        self.assertEqual(sim.agent.fault, "rearme necessário")
        self.assertEqual(sim.broker.retained[PREFIX + "status"].payload, b"online")

    def test_mqtt_reconnect_between_ticks_still_disarms(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.send("vel", linear=.4, angular=0.)
        sim.step()
        self.assertTrue(any(sim.board.pwm))

        sim.agent_bus.close(abrupt=True)
        sim.agent_bus.connect()
        sim.step()
        sim.zero()
        self.assertFalse(sim.agent.armed)
        self.assertEqual(sim.agent.fault, "conexão MQTT interrompida")

    def test_topics_qos_retain_simulated_battery_and_last_will(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.step()
        recorded = [(topic, payload, qos, retain) for topic, payload, qos, retain in sim.broker.history]
        self.assertIn((PREFIX + "status", b"online", 1, True), recorded)
        initial = sim.epoch + 25
        self.assertIn((PREFIX + "state", b'{"ts":1700000000025,"state":"IDLE"}', 1, True), recorded)
        self.assertIn((PREFIX + "mode", b'{"ts":1700000000025,"mode":"MANUAL"}', 1, True), recorded)
        self.assertIn((PREFIX + "mission", b'{"ts":1700000000025,"tags":[]}', 1, True), recorded)
        battery = next((json.loads(v), qos, retain) for t, v, qos, retain in recorded if t.endswith("/battery"))
        self.assertEqual(battery[1:], (0, False))
        self.assertEqual({"ts", "v", "pct", "i"}, battery[0].keys())
        self.assertEqual(battery[0]["ts"], initial)
        self.assertEqual(sim.agent_bus.will, (PREFIX + "status", b"offline", 1, True))
        self.assertEqual(sim.agent.cfg.mode, "SIMULATION")
        sim.agent_bus.close(abrupt=True)
        self.assertEqual(sim.broker.history[-1], sim.agent_bus.will)
        self.assertEqual(sim.broker.retained[PREFIX + "status"].payload, b"offline")
        sim.agent_bus.connect()
        sim.step()
        self.assertEqual(sim.broker.retained[PREFIX + "status"].payload, b"online")
        self.assertFalse(sim.agent.armed)
        self.assertTrue(all(t.startswith(PREFIX) or t == ARENA_TOPIC for t, *_ in sim.broker.history))

    def test_physical_policy_rejects_stale_or_timestamp_free_motion(self):
        sim = Scenario()
        sim.agent.cfg = replace(sim.agent.cfg, mode="HARDWARE")
        sim.step()
        sim.arm()
        sim.broker.publish(PREFIX + "cmd/vel", b'{"linear":0.5,"angular":0}', 0, False)
        sim.step()
        sim.zero()
        expired = json.dumps({"ts": sim.timestamp - 100, "linear": .5, "angular": 0}).encode()
        sim.broker.publish(PREFIX + "cmd/vel", expired, 0, False)
        sim.step()
        sim.zero()
        sim.send("vel", linear=.5, angular=0)
        sim.step()
        self.assertTrue(any(sim.board.pwm))

    def test_detection_one_per_track_and_mission(self):
        sim = Scenario()
        sim.step()
        sim.arm()
        sim.step(30)
        detections = [(json.loads(v), qos, retain) for t, v, qos, retain in sim.broker.history
                      if t == PREFIX + "detection"]
        self.assertEqual(len(detections), 1)
        value, qos, retain = detections[0]
        self.assertEqual((qos, retain), (1, False))
        self.assertEqual(value["tag"], 11)
        self.assertEqual(value["artifact"], "cilindro")
        self.assertEqual(json.loads(sim.broker.retained[PREFIX + "mission"].payload)["tags"],
                         [{"id": 11, "status": "ENCONTRADA"}])

    def test_stale_retained_velocity_and_station_dispatch(self):
        sim = Scenario()
        sim.step()
        sim.broker.publish(PREFIX + "cmd/vel", b'{"linear":1,"angular":0}', 1, True)
        sim.agent_bus.close()
        sim.agent_bus.connect()
        sim.step(16)
        sim.arm()
        sim.zero()
        station = Station(sim.station_bus, {}, sim.agent)
        payload = {"name": "vel", "source": "browser", "seq": 3, "payload": {"linear": .7, "angular": 0}}
        station.control(payload)
        station.control(payload | {"seq": 2})
        self.assertEqual(sum(t == PREFIX + "cmd/vel" for t, *_ in sim.broker.history), 2)
        self.assertTrue(station.snapshot()["video"]["local"])

    def test_late_station_receives_retained_state(self):
        sim = Scenario()
        sim.step()
        bus = MemoryClient(sim.broker, ((PREFIX + "state", 1), (ARENA_TOPIC, 1)))
        s = Station(bus, {})
        s.step()
        snapshot = s.snapshot()
        self.assertEqual(snapshot["state"], "IDLE")
        self.assertEqual(snapshot["arena"]["round"], 1)
        self.assertEqual(sim.scene.frame()[:8], b"\x89PNG\r\n\x1a\n")


class VideoTests(TestCase):
    def test_whip_authentication_includes_the_team_id(self):
        from base64 import b64decode
        from secrets import token_urlsafe

        secret = token_urlsafe(15)
        for format_ in ("basic", "bearer"):
            with self.subTest(format_=format_), patch.dict(os.environ, {
                "WHIP_HOST": "127.0.0.1", "WHIP_AUTH": format_, "WHIP_PASSWORD": secret
            }):
                _, host, port, auth = whip_target()
                self.assertEqual((host, port), ("127.0.0.1", 8889))
                scheme, value = auth.split(" ", 1)
                self.assertEqual(scheme.lower(), format_)
                if format_ == "basic":
                    value = b64decode(value).decode()
                self.assertTrue(value == f"rover03:{secret}")

    def test_mac_camera_uses_avfoundation_without_audio(self):
        with patch("rover.video.binary", return_value="ffmpeg"):
            cmd = camera_command("mac-camera", 24, 1200, "udp://127.0.0.1:5000", camera_index=2)
            self.assertEqual(cmd[cmd.index("-f") + 1], "avfoundation")
            self.assertEqual(cmd[cmd.index("-i") + 1], "2:none")
            self.assertIn("-an", cmd)
            self.assertIn("scale=640:480,fps=24", cmd)
            with self.assertRaises(ValueError):
                camera_command("mac-camera", 24, 1200, "udp://127.0.0.1:5000", camera_index=-1)

    def test_encoder_constraints_and_whip_route(self):
        self.assertEqual(WHIP_PATH, "/rover/rover03/whip")
        with self.assertRaises(ValueError):
            encoder_args(31, 800)
        with self.assertRaises(ValueError):
            encoder_args(24, 1501)
        cfg = strict_json(Path("config/gs.json").read_bytes())["video"]
        self.assertEqual(mediamtx_config(cfg)["paths"]["pov"]["source"], "udp+mpegts://0.0.0.0:5000")
        proxy = SimpleNamespace(port=41135, path="/private" + WHIP_PATH)
        self.assertIn(WHIP_PATH, mediamtx_config(cfg, proxy)["paths"]["pov"]["forward"][0]["dest"])

    def test_actual_ffmpeg_stream(self):
        try:
            ffmpeg = binary("ffmpeg")
        except ValueError:
            self.skipTest("FFmpeg indisponível")
        with tempfile.TemporaryDirectory() as directory:
            for fps, kbps in ((24, 1200), (30, 1500)):
                p = Path(directory, f"pattern-{fps}.h264")
                subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                                f"testsrc2=size=640x480:rate={fps}", "-t", "3.1", *encoder_args(fps, kbps),
                                "-f", "h264", str(p)], check=True, timeout=10)
                result = verify_h264(p, fps)
                self.assertEqual(result["keyframes"], [0, fps, 2*fps, 3*fps])
                self.assertLessEqual(result["bitrate_kbps"], 1500)
