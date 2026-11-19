"""Build a deterministic diagnostics payload; this is not an SD-card OS image."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


def build(destination):
    root = Path(__file__).resolve().parent
    files = {'health.py': (root/'runtime/health.py').read_bytes()}
    files.update({name: (root/'systemd'/name).read_bytes()
                  for name in ('zymyr-health.service', 'zymyr-health.timer')})
    files['manifest.json'] = (json.dumps({name: hashlib.sha256(value).hexdigest()
                                        for name, value in files.items()}, sort_keys=True, indent=2)+'\n').encode()
    files['install_bench.py'] = (root/'install_bench.py').read_bytes()
    archive_bytes = io.BytesIO()
    with tarfile.open(fileobj=archive_bytes, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for name, value in sorted(files.items()):
            info = tarfile.TarInfo('zymyr-bench/'+name)
            info.size = len(value)
            info.mode = 0o644
            info.mtime = 0
            archive.addfile(info, io.BytesIO(value))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(gzip.compress(archive_bytes.getvalue(), mtime=0))
    destination.with_suffix(destination.suffix+'.sha256').write_text(
        hashlib.sha256(destination.read_bytes()).hexdigest()+'  '+destination.name+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('artifacts/zymyr-pi-bench.tar.gz'))
    build(parser.parse_args().output)
