"""Staged first-flight procedure with a written report.

    ZYMYR_TOKEN=... python3 -m zymyr.first_flight            # all stages, asks before each
    python3 -m zymyr.first_flight --stages hover_low hover   # selected stages

Every stage asks the operator to confirm the cage is clear and to type the confirmation
word. Ctrl+C at any time requests an emergency landing. All movement goes through the
mission service, so the supervisor's geofence, speed, height, lease and deadline checks
apply unchanged. The report records what happened; it is not a certification.

On real hardware the PX4 backend stays disabled until the team deliberately enables it
after bench checks (see HANDOFF.md); this script does not change that.
"""
import argparse
import datetime
import json
import math
import sys
import threading
import time
from pathlib import Path

from .client import Drone
from .core import FlightError
from .preflight import run as preflight

HOLD_TOLERANCE_M = 0.12  # same as the supervisor's arrival tolerance

STAGES = {
    "hover_low": dict(ru="Зависание на 0,5 м, 10 с (рекомендуется привязь)", height=0.5, hold=10),
    "hover": dict(ru="Зависание на 0,8 м, 15 с", height=0.8, hold=15),
    "yaw": dict(ru="Поворот на 90° и обратно на 0,8 м", height=0.8, hold=3, yaw=[math.pi / 2, 0.0]),
    "square": dict(ru="Квадрат 0,6 м на 0,8 м, 0,3 м/с", height=0.8, hold=2,
                   route=[(0.6, 0.0), (0.6, 0.6), (0.0, 0.6), (0.0, 0.0)]),
}


class Sampler:
    """Samples telemetry in the background while a stage runs."""

    def __init__(self, drone, period=0.1):
        self.drone, self.period, self.rows, self.halt = drone, period, [], threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        start = time.monotonic()
        while not self.halt.wait(self.period):
            try:
                t = self.drone.get_telemetry()
            except FlightError:
                continue
            if t.valid and t.fresh:
                self.rows.append((round(time.monotonic() - start, 2), t.x, t.y, t.z, t.yaw, t.battery))

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.halt.set()
        self.thread.join(1)


def hold_stats(rows, target):
    if not rows:
        return dict(samples=0)
    dh = [math.hypot(r[1] - target[0], r[2] - target[1]) for r in rows]
    dz = [abs(r[3] - target[2]) for r in rows]
    return dict(samples=len(rows), max_horizontal_m=round(max(dh), 3), max_vertical_m=round(max(dz), 3),
                within_tolerance=max(dh) <= HOLD_TOLERANCE_M and max(dz) <= HOLD_TOLERANCE_M)


def fly_stage(drone, name, spec, speed=0.3):
    result = dict(stage=name, description=spec["ru"])
    started = time.monotonic()
    battery_start = drone.get_telemetry().battery
    drone.takeoff(spec["height"])
    with Sampler(drone) as hold:
        here = drone.get_position()
        target = (here.x, here.y, spec["height"])
        drone.wait(spec["hold"])
    result["hold"] = hold_stats(hold.rows, target)
    for yaw in spec.get("yaw", []):
        drone.set_yaw(yaw)
        drone.wait(spec["hold"])
    if "route" in spec:
        legs = []
        for x, y in spec["route"]:
            p = drone.navigate(x, y, spec["height"], speed=speed)
            legs.append(dict(target=[x, y], reached=[round(p.x, 3), round(p.y, 3), round(p.z, 3)],
                             error_m=round(math.hypot(p.x - x, p.y - y), 3)))
            drone.wait(spec["hold"])
        result["route"] = legs
    drone.land()
    t = drone.get_telemetry()
    result.update(landed=t.landed, duration_s=round(time.monotonic() - started, 1),
                  battery_used=round(battery_start - t.battery, 3))
    result["passed"] = bool(t.landed and result["hold"].get("within_tolerance", False)
                            and all(leg["error_m"] <= HOLD_TOLERANCE_M for leg in result.get("route", [])))
    return result


def ask(stage_text, answer=input):
    print("\nСледующий этап: %s" % stage_text)
    print("Пропеллеры проверены, люди вне клетки, пульт у пилота, привязь при необходимости.")
    return answer("Введите ДА, чтобы начать (другое — пропустить и закончить): ").strip().lower() in ("да", "yes", "иә")


def main(argv=None, answer=input, endpoint=None, token=None, out_dir="artifacts/first-flight"):
    parser = argparse.ArgumentParser(description="Staged first-flight procedure")
    parser.add_argument("--stages", nargs="+", choices=list(STAGES), default=list(STAGES))
    args = parser.parse_args(argv)
    report = dict(schema=1, started=datetime.datetime.now().isoformat(timespec="seconds"),
                  note="Operator report; not a certification", stages=[])
    ok, checks = preflight(endpoint, token, host=endpoint is None)
    report["preflight"] = [dict(check=k, passed=p, detail=d) for k, p, d in checks]
    if not ok:
        print("Проверка перед взлётом не пройдена. Запустите python3 -m zymyr.preflight и исправьте пункты с ✗.")
        report["result"] = "preflight_failed"
    else:
        drone = None
        try:
            for index, name in enumerate(args.stages):
                if not ask(STAGES[name]["ru"], answer):
                    report["result"] = "stopped_by_operator"
                    break
                if index:
                    # One session per stage. The previous stage passed and ended with a normal
                    # landing; the operator has just confirmed the next one, so clear that
                    # landing latch (allowed only landed, disarmed and with fresh telemetry).
                    Drone(endpoint, token)._request("reset")
                try:
                    with Drone(endpoint, token) as drone:
                        stage = fly_stage(drone, name, STAGES[name])
                except FlightError as exc:
                    report["stages"].append(dict(stage=name, passed=False, error=exc.code, message=str(exc)))
                    report["result"] = "stage_failed"
                    break
                report["stages"].append(stage)
                print("%s: %s" % (name, "пройден" if stage["passed"] else "НЕ пройден"), json.dumps(stage["hold"]))
                if not stage["passed"]:
                    report["result"] = "stage_failed"
                    break
            else:
                report["result"] = "all_stages_passed"
        except KeyboardInterrupt:
            Drone(endpoint, token).emergency_stop()
            report["result"] = "emergency_stop_by_operator"
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    path = Path(out_dir) / ("first-flight-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print("\nИтог: %s. Отчёт: %s" % (report["result"], path))
    return 0 if report["result"] == "all_stages_passed" else 1


if __name__ == "__main__":
    sys.exit(main())
