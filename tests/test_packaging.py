"""Packaging checks use a clean source fixture, not previous local artifacts."""
import hashlib
import json
import zipfile
import pytest
from tools.package_handoff import package, FILES, EVIDENCE


def source(tmp_path):
    for name in FILES:
        (tmp_path/name).write_text('source')
    return tmp_path


def test_clean_checkout_without_reports(tmp_path):
    root=source(tmp_path)
    path=package(root)
    with zipfile.ZipFile(path) as z:
        status=json.loads(z.read('zymyr/PACKAGE_STATUS.json'))
        assert status['evidence_missing']==EVIDENCE
        assert not status['evidence_included']
        manifest=json.loads(z.read('zymyr/MANIFEST-SHA256.json'))
        assert all(hashlib.sha256(z.read('zymyr/'+k)).hexdigest()==v for k,v in manifest.items())


def test_reports_are_optional_but_sources_are_required(tmp_path):
    root=source(tmp_path)
    (root/'artifacts').mkdir()
    (root/'artifacts/local-tests.xml').write_text('<testsuites/>')
    with zipfile.ZipFile(package(root)) as z:
        status=json.loads(z.read('zymyr/PACKAGE_STATUS.json'))
        assert status['evidence_included']==['local-tests.xml']
    (root/'ARCHITECTURE.md').unlink()
    with pytest.raises(FileNotFoundError):package(root)


def test_caches_excluded_and_symlinks_rejected(tmp_path):
    root=source(tmp_path)
    cache=root/'web/node_modules/example';cache.mkdir(parents=True)
    (cache/'file.js').write_text('cache')
    for directory in ('sdk/python/build', 'sdk/python/zymyr.egg-info'):
        generated=root/directory
        generated.mkdir(parents=True)
        (generated/'generated.txt').write_text('not source')
    with zipfile.ZipFile(package(root)) as z:
        assert not any('node_modules' in name or '.egg-info' in name or '/build/' in name for name in z.namelist())
    (root/'web/link').symlink_to(root/'README.md')
    with pytest.raises(ValueError):package(root)
