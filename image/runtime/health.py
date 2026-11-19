"""Read-only host diagnostics. Does not open flight-control devices or execute commands."""
import argparse
import json
import os
from pathlib import Path
import platform
import tempfile
import time


def read_text(path):
    try:
        return path.read_text().strip().rstrip('\x00')
    except (OSError, UnicodeError):
        return None


def collect(root=Path('/')):
    model = read_text(root / 'proc/device-tree/model')
    release = read_text(root / 'etc/os-release') or ''
    os_fields = {}
    for line in release.splitlines():
        key, separator, value = line.partition('=')
        if separator and key in ('ID', 'VERSION_ID'):
            os_fields[key] = value.strip('"')
    temperatures = []
    for zone in sorted((root / 'sys/class/thermal').glob('thermal_zone*')):
        value = read_text(zone / 'temp')
        try:
            number = int(value) / 1000
        except (ValueError, TypeError):
            continue
        if -50 <= number <= 200:
            temperatures.append(dict(sensor=read_text(zone / 'type'), celsius=number))
    # Device names only: do not collect USB serials, SSIDs, environment or credentials.
    devices = {}
    for name, pattern in [('video', 'video*'), ('serial', 'ttyAMA*')]:
        devices[name] = [p.name for p in sorted((root / 'dev').glob(pattern))]
    profile = bool(model and 'Raspberry Pi 5' in model and
                   os_fields == {'ID': 'ubuntu', 'VERSION_ID': '24.04'})
    return dict(schema_version=1, collected_unix=time.time(), model=model,
                os=os_fields, kernel=platform.release(), temperatures=temperatures,
                devices=devices, target_profile_matches=profile,
                flight_ready=False,
                scope='Host inventory only; camera capture, power stability and flight acceptance unverified')


def write_atomic(path, report):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp avoids predictable temporary names and creates a private file.
    fd, temporary = tempfile.mkstemp(prefix='.health-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w') as output:
            json.dump(report, output, allow_nan=False, indent=2)
            output.write('\n')
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = collect()
    if args.output:
        write_atomic(args.output, report)
    else:
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
