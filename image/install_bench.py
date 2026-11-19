"""Install a verified diagnostics-only payload on Ubuntu 24.04 Raspberry Pi 5."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess

FILES = {
    'health.py': '/opt/zymyr-bench/health.py',
    'zymyr-health.service': '/etc/systemd/system/zymyr-health.service',
    'zymyr-health.timer': '/etc/systemd/system/zymyr-health.timer',
}


def verify_payload(payload):
    manifest_path = payload / 'manifest.json'
    if manifest_path.is_symlink():
        raise ValueError('Manifest must not be a symlink')
    manifest = json.loads(manifest_path.read_text())
    if not isinstance(manifest, dict) or set(manifest) != set(FILES):
        raise ValueError('Unexpected payload manifest')
    for name, digest in manifest.items():
        path = payload / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Payload must contain regular files')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Payload digest mismatch: ' + name)
    return manifest


def target_matches(root=Path('/'), architecture=None):
    try:
        model = (root / 'proc/device-tree/model').read_text()
        release = (root / 'etc/os-release').read_text()
    except OSError:
        return False
    fields = dict(line.split('=', 1) for line in release.splitlines() if '=' in line)
    return ('Raspberry Pi 5' in model and fields.get('ID', '').strip('"') == 'ubuntu'
            and fields.get('VERSION_ID', '').strip('"') == '24.04'
            and (architecture or platform.machine()) == 'aarch64')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('payload', type=Path)
    parser.add_argument('--apply', action='store_true', help='Install and enable diagnostics on target Pi')
    args = parser.parse_args()
    manifest = verify_payload(args.payload)
    print(json.dumps(dict(files=FILES, target_matches=target_matches(), apply=args.apply), indent=2))
    if not args.apply:
        return 0
    if os.geteuid() != 0 or not target_matches():
        parser.error('Installation requires root on Ubuntu 24.04 arm64 Raspberry Pi 5')
    # Refuse overwrites: updates require explicit removal/review of the installed version.
    if any(Path(target).exists() or Path(target).is_symlink() for target in FILES.values()):
        parser.error('Existing installation detected; review and remove it before replacing')
    for parent in ('/opt/zymyr-bench', '/etc/systemd/system'):
        if Path(parent).is_symlink():
            parser.error('Installation directory must not be a symlink')
    for name, target in FILES.items():
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Verify the copied bytes again before any service is enabled.
        shutil.copyfile(args.payload / name, path)
        path.chmod(0o644)
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest[name]:
            raise RuntimeError('Installed file checksum mismatch')
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'enable', '--now', 'zymyr-health.timer'], check=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
