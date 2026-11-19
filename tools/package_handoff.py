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

def main():
    output=ROOT/'artifacts';output.mkdir(exist_ok=True)
    destination=output/'BULAN-ZYMYR-v0.1.0a1-developer-handoff.zip'
    paths=[ROOT/name for name in FILES]
    for directory in DIRECTORIES:
        paths.extend(path for path in (ROOT/directory).rglob('*') if path.is_file()
                     and '__pycache__' not in path.parts and '.pyc'!=path.suffix)
    paths.extend([ROOT/'artifacts/local-tests.xml', ROOT/'artifacts/harness-tests.xml', ROOT/'artifacts/pi-bench-tests.xml', ROOT/'artifacts/feedback-tests.xml', ROOT/'artifacts/acceptance-tool-tests.xml'])
    paths.extend((ROOT/'artifacts/markers').glob('*'))
    paths.extend((ROOT/'artifacts/web').glob('*'))
    paths=sorted(set(paths))
    manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    with zipfile.ZipFile(destination,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths:archive.write(path,'zymyr/'+str(path.relative_to(ROOT)))
        archive.writestr('zymyr/MANIFEST-SHA256.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None:raise RuntimeError('Archive integrity check failed')
    digest=hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix('.zip.sha256').write_text(digest+'  '+destination.name+'\n')
    print(str(destination));print(str(len(paths))+' source and evidence files')

if __name__=='__main__':main()
