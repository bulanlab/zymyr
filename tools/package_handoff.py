"""Package only project deliverables, excluding local caches and unrelated work."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]
FILES=["README.md","README.ru.md","README.kk.md","README.en.md","ARCHITECTURE.md",
       "PRODUCT.md","HARDWARE.md","PROPULSION.md","LAYOUT.md","COURSE.md","FLIGHT_WORKFLOW.md",
       "SDK_SPEC.md","HANDOFF.md","VALIDATION.md","PLAN.md","LICENSE","LICENSE-MATERIALS",
       "NOTICE","THIRD_PARTY.md","compose.yaml","pytest.ini","mkdocs.yml",".gitignore",".dockerignore"]
DIRECTORIES=["hardware","sdk","ros2","sim","examples","lessons","tests","tools","config","docs","design","image","web",".github","reports"]

EVIDENCE = ["local-tests.xml", "harness-tests.xml", "pi-bench-tests.xml",
            "feedback-tests.xml", "acceptance-tool-tests.xml", "packaging-tests.xml", "sitl-validator-tests.xml"]
EXCLUDED = {"__pycache__", ".pytest_cache", ".venv", "node_modules", ".git", "build", "dist", "site"}


def package(root=ROOT):
    root = Path(root)
    paths = [root/name for name in FILES]
    missing = [str(p.relative_to(root)) for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError("Required sources missing: " + ", ".join(missing))
    for directory in DIRECTORIES:
        paths.extend(p for p in (root/directory).rglob('*') if p.is_file()
                     and not EXCLUDED.intersection(p.relative_to(root).parts)
                     and not any(part.endswith('.egg-info') for part in p.relative_to(root).parts)
                     and p.suffix != '.pyc')
    evidence = [root/'artifacts'/name for name in EVIDENCE]
    paths.extend(p for p in evidence if p.is_file())
    for directory in ('markers', 'web'):
        paths.extend(p for p in (root/'artifacts'/directory).glob('*') if p.is_file())
    paths = sorted(set(paths))
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("Refusing linked or external package input: " + str(path))
    manifest = {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    status = dict(scope="Source handoff, not flight approval",
                  evidence_included=[p.name for p in evidence if p.is_file()],
                  evidence_missing=[p.name for p in evidence if not p.is_file()],
                  note="Report presence does not prove freshness or a passing result")
    output = root/'artifacts'
    output.mkdir(exist_ok=True)
    destination = output/'BULAN-ZYMYR-v0.1.0a1-developer-handoff.zip'
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, 'zymyr/'+str(path.relative_to(root)))
        archive.writestr('zymyr/MANIFEST-SHA256.json', json.dumps(manifest, indent=2))
        archive.writestr('zymyr/PACKAGE_STATUS.json', json.dumps(status, indent=2))
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise RuntimeError('Archive integrity check failed')
    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix('.zip.sha256').write_text(digest+'  '+destination.name+'\n')
    return destination


def main():
    print(package())


if __name__ == '__main__':
    main()
