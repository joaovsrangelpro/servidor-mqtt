"""Análise de bancada e pulsos limitados para calibração de locomoção."""
from argparse import ArgumentParser
import csv
import json
import math
import time

from rover.config import integer, load, number
from rover.drive import BoardHardware
from rover.wire import BoardClient, SerialTransport


def analyze(rows, radius, gear_ratio, track):
    """Use signed counts and independently measured travel in metres."""
    result = []
    for row in rows:
        pwm = number(float(row["pwm"]), -1, 1)
        seconds = number(float(row["seconds"]), .05, 600)
        counts = int(row["ticks"])
        travel = number(float(row["travel_m"]), -100, 100)
        cpr = abs(counts) * math.tau * radius / (abs(travel) * gear_ratio) if travel else None
        ratio = abs(travel / seconds / pwm) if pwm else None
        result.append({"channel": int(row["channel"]), "pwm": pwm, "mps": travel / seconds,
                       "encoder_cpr": cpr, "mps_per_pwm": ratio,
                       "check_motor_direction": bool(travel and pwm * travel < 0),
                       "check_encoder_direction": bool(travel and travel * counts < 0)})
    alignment = []
    for row in rows:
        left, right = row.get("left_m"), row.get("right_m")
        if left not in (None, "") and right not in (None, ""):
            alignment.append((number(float(right)) - number(float(left))) / track)
    return {"samples": result, "yaw_drift_rad": alignment}


def suggest_pi(rows, desired_seconds=None):
    """Estima ganho estático e constante de tempo de uma resposta a degrau."""
    times = [number(float(row["time_s"]), 0, 600) for row in rows]
    if len(times) < 8 or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("a resposta precisa de oito amostras em ordem de tempo")
    duties = [number(float(row["pwm"]), -1, 1) for row in rows]
    if not duties[0] or any(abs(duty - duties[0]) > .001 for duty in duties):
        raise ValueError("selecione um trecho com PWM constante após um degrau partindo do repouso")
    speeds = [number(float(row["speed_mps"]), -5, 5) for row in rows]
    tail = speeds[-5:]
    steady = sum(tail) / len(tail)
    if steady * duties[0] <= 0 or max(tail) - min(tail) > abs(steady) * .15:
        raise ValueError("resposta em regime instável ou incompatível com o PWM")
    if abs(speeds[0]) > abs(steady) * .20:
        raise ValueError("a primeira amostra deve estar próxima do repouso")
    reached = next((time_ for time_, speed in zip(times[1:], speeds[1:])
                    if speed / steady >= .632), None)
    if reached is None:
        raise ValueError("a resposta não atingiu 63% do regime")
    tau = reached - times[0]
    gain = steady / duties[0]
    desired = max(.10, 2 * tau) if desired_seconds is None else number(desired_seconds, .1, 30)
    kp = tau / (gain * desired)
    return {"plant_gain": gain, "tau_s": tau, "target_s": desired, "kp": kp, "ki": kp / tau, "kd": 0.}


def pulse(settings, channel, duty, duration):
    integer(channel, 0, len(settings.drive.channels)-1)
    duty = number(duty, -.15, .15)
    duration = number(duration, .05, .25)
    link = SerialTransport(settings.serial)
    board = BoardClient(link, settings.serial["profile"], len(settings.drive.channels))
    driver = BoardHardware(board)
    now = time.monotonic
    pwm = [0.] * len(settings.drive.channels)
    pwm[channel] = math.copysign(min(abs(duty), settings.drive.pwm_max), duty)
    try:
        before = board.telemetry(now())
        try:
            board.arm(now())
            start = now()
            while now() - start < duration:
                driver.command(tuple(pwm), now())
                time.sleep(.02)
        finally:
            driver.stop(now())
        after = board.telemetry(now())
    finally:
        link.close()
    return {"channel": channel, "pwm": pwm[channel], "ticks": after.ticks[channel] - before.ticks[channel]}


def cli():
    p = ArgumentParser()
    sub = p.add_subparsers(required=True, dest="op")
    fit = sub.add_parser("analyze")
    fit.add_argument("csv")
    fit.add_argument("--config", default="config/hardware.local.json")
    pid = sub.add_parser("pid")
    pid.add_argument("csv")
    pid.add_argument("--target-seconds", type=float)
    jog = sub.add_parser("pulse")
    jog.add_argument("--config", default="config/hardware.local.json")
    jog.add_argument("--channel", type=int, required=True)
    jog.add_argument("--duty", type=float, required=True)
    jog.add_argument("--seconds", type=float, required=True)
    jog.add_argument("--confirm", choices=("rodas-suspensas",), required=True)
    args = p.parse_args()
    try:
        if args.op == "pulse":
            settings = load(args.config, "HARDWARE")
            report = pulse(settings, args.channel, args.duty, args.seconds)
        else:
            with open(args.csv, newline="") as source:
                rows = list(csv.DictReader(source))
            if args.op == "pid":
                report = suggest_pi(rows, args.target_seconds)
            else:
                d = load(args.config).drive
                report = analyze(rows, d.radius, d.gear_ratio, d.track)
        print(json.dumps(report))
    except (ValueError, OSError, KeyError, TypeError) as error:
        p.exit(1, f"Calibração interrompida ({type(error).__name__}).\n")


if __name__ == "__main__":
    cli()
