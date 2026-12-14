"""Preflight check: one command before each flight session, read-only.

    python3 -m zymyr.preflight            # Russian
    python3 -m zymyr.preflight --lang kk  # Kazakh / --lang en
    python3 -m zymyr.preflight --json     # machine-readable

It only reads the mission service status, the camera status and the host (temperature,
disk, load). It never acquires a session, arms or commands the aircraft. Exit code 0
means every check passed; anything else means do not fly.
"""
import argparse
import json
import os
import shutil
import sys

from .client import Drone
from .core import FlightError

# Margin over the supervisor's own landing threshold, so a session does not start with
# a battery that will force a landing a minute later.
BATTERY_START_MIN = 0.6
CPU_TEMP_MAX_C = 75.0
DISK_FREE_MIN_MB = 500

TEXT = {
 "ru": {"service": "Служба полёта отвечает", "fresh": "Телеметрия PX4 свежая", "position": "Позиция определена",
        "map": "Камера видит метки на полу", "ev": "PX4 использует позицию по меткам", "height": "PX4 использует высоту по меткам",
        "attitude": "Положение в пространстве выровнено", "channels": "Все каналы PX4 на связи",
        "battery": "Заряд батареи для начала урока", "landed": "Дрон на земле и не вооружён",
        "latch": "Нет активной аварийной остановки", "video": "Видео с камеры свежее",
        "temp": "Температура процессора", "disk": "Свободное место для журналов", "load": "Загрузка процессора",
        "ok": "МОЖНО ЛЕТАТЬ", "no": "НЕ ЛЕТАТЬ: исправьте пункты с ✗", "skip": "нет данных на этом компьютере",
        "unreachable": "Служба не отвечает: запустите её и проверьте ключ"},
 "kk": {"service": "Ұшу қызметі жауап береді", "fresh": "PX4 телеметриясы жаңа", "position": "Орын анықталған",
        "map": "Камера едендегі маркерлерді көреді", "ev": "PX4 маркер бойынша орынды қолданады", "height": "PX4 маркер бойынша биіктікті қолданады",
        "attitude": "Кеңістіктегі қалып түзетілген", "channels": "PX4 барлық арналары байланыста",
        "battery": "Сабақты бастауға батарея заряды", "landed": "Дрон жерде және қаруланбаған",
        "latch": "Белсенді апаттық тоқтату жоқ", "video": "Камера бейнесі жаңа",
        "temp": "Процессор температурасы", "disk": "Журналдарға бос орын", "load": "Процессор жүктемесі",
        "ok": "ҰШУҒА БОЛАДЫ", "no": "ҰШПАҢЫЗ: ✗ белгісі бар тармақтарды түзетіңіз", "skip": "бұл компьютерде дерек жоқ",
        "unreachable": "Қызмет жауап бермейді: оны іске қосып, кілтті тексеріңіз"},
 "en": {"service": "Flight service responds", "fresh": "PX4 telemetry is fresh", "position": "Position is known",
        "map": "Camera sees the floor markers", "ev": "PX4 fuses marker position", "height": "PX4 fuses marker height",
        "attitude": "Attitude is aligned", "channels": "All PX4 channels are alive",
        "battery": "Battery to start a lesson", "landed": "Drone is on the ground and disarmed",
        "latch": "No emergency stop is latched", "video": "Camera video is fresh",
        "temp": "CPU temperature", "disk": "Free space for logs", "load": "CPU load",
        "ok": "CLEAR TO FLY", "no": "DO NOT FLY: fix the items marked ✗", "skip": "not available on this computer",
        "unreachable": "Service does not respond: start it and check the credential"}}


def host_checks(root="/", thermal="/sys/class/thermal/thermal_zone0/temp", loadavg="/proc/loadavg"):
    out = []
    try:
        temp = int(open(thermal).read().strip()) / 1000
        out.append(("temp", temp <= CPU_TEMP_MAX_C, "%.0f °C (≤ %.0f)" % (temp, CPU_TEMP_MAX_C)))
    except (OSError, ValueError):
        out.append(("temp", None, None))
    free = shutil.disk_usage(root).free // (1024 * 1024)
    out.append(("disk", free >= DISK_FREE_MIN_MB, "%d MB (≥ %d)" % (free, DISK_FREE_MIN_MB)))
    try:
        load = float(open(loadavg).read().split()[0])
        cores = os.cpu_count() or 1
        out.append(("load", load <= cores * 0.8, "%.2f / %d" % (load, cores)))
    except (OSError, ValueError, IndexError):
        out.append(("load", None, None))
    return out


def service_checks(status, video):
    d = status.get("diagnostics") or {}
    channels = d.get("channels") or {}
    dead = sorted(k for k, c in channels.items() if not c.get("publishers") or (c.get("age") or 99) > 1.0)
    out = [
        ("fresh", bool(status.get("telemetry_fresh")), None),
        ("position", bool(status.get("position_valid")), None),
    ]
    if d:
        out += [("map", bool(d.get("map_observation_fresh")), None),
                ("ev", bool(d.get("external_position_fused")), None),
                ("height", bool(d.get("external_height_fused")), None),
                ("attitude", bool(d.get("attitude_aligned")), None),
                ("channels", not dead and bool(channels), ", ".join(dead) or None)]
    battery = status.get("battery")
    out += [("battery", isinstance(battery, (int, float)) and battery >= BATTERY_START_MIN,
             "%.0f %% (≥ %.0f %%)" % ((battery or 0) * 100, BATTERY_START_MIN * 100)),
            ("landed", bool(status.get("landed")) and not status.get("armed"), status.get("state")),
            ("latch", not status.get("latched"), status.get("reason"))]
    if video is not None and video.get("configured", True):
        age = video.get("age")
        out.append(("video", bool(video.get("available")), "%.2f s" % age if isinstance(age, (int, float)) else None))
    return out


def run(endpoint=None, token=None, lang="ru", host=True):
    drone = Drone(endpoint, token)
    checks = []
    try:
        status = drone._request("status")
        try:
            video = drone._request("video_status")
        except FlightError:
            video = None
        checks.append(("service", True, None))
        checks += service_checks(status, video)
    except FlightError as exc:
        checks.append(("service", False, "%s: %s" % (exc.code, TEXT[lang]["unreachable"])))
    if host:
        checks += host_checks()
    ok = all(passed is not False for _, passed, _ in checks) and checks[0][1]
    return ok, checks


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only preflight check")
    parser.add_argument("--lang", choices=sorted(TEXT), default="ru")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--endpoint")
    args = parser.parse_args(argv)
    ok, checks = run(args.endpoint, lang=args.lang)
    t = TEXT[args.lang]
    if args.json:
        print(json.dumps(dict(ok=ok, checks=[dict(check=k, passed=p, detail=d) for k, p, d in checks]),
                         ensure_ascii=False, indent=2))
    else:
        for key, passed, detail in checks:
            mark = "✓" if passed else ("·" if passed is None else "✗")
            extra = detail if passed is not None else t["skip"]
            print("%s %s%s" % (mark, t[key], " — %s" % extra if extra else ""))
        print()
        print(t["ok"] if ok else t["no"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
