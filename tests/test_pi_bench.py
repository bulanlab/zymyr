import hashlib
import json
from pathlib import Path
import tarfile
import pytest
from image.build_bench import build
from image.install_bench import target_matches, verify_payload
from image.runtime.health import collect, write_atomic


def host(root):
    (root/'proc/device-tree').mkdir(parents=True)
    (root/'proc/device-tree/model').write_text('Raspberry Pi 5 Model B\x00')
    (root/'etc').mkdir()
    (root/'etc/os-release').write_text('ID=ubuntu\nVERSION_ID="24.04"\nSECRET=not-collected\n')
    return root


def payload(tmp_path):
    archive = tmp_path/'payload.tar.gz'
    build(archive)
    with tarfile.open(archive) as handle:
        # The archive was just generated locally from the fixed file allowlist.
        for member in handle.getmembers():
            path = tmp_path/member.name
            assert path.resolve().is_relative_to(tmp_path.resolve())
            assert member.isfile()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(handle.extractfile(member).read())
    return tmp_path/'zymyr-bench'


def test_deterministic_build(tmp_path):
    a=tmp_path/'a.tar.gz';b=tmp_path/'b.tar.gz'
    build(a);build(b)
    assert a.read_bytes() == b.read_bytes()
    with tarfile.open(a) as archive:
        assert len(archive.getmembers()) == 5
        assert all(m.isfile() and m.mtime == 0 for m in archive.getmembers())


def test_payload_integrity(tmp_path):
    assert len(verify_payload(payload(tmp_path))) == 3


def test_modified_payload_rejected(tmp_path):
    folder = payload(tmp_path)
    (folder/'health.py').write_text('changed')
    with pytest.raises(ValueError, match='digest'):
        verify_payload(folder)


def test_symlink_payload_rejected(tmp_path):
    folder = payload(tmp_path)
    source = folder/'health.py'
    source.rename(folder/'other.py')
    source.symlink_to(folder/'other.py')
    with pytest.raises(ValueError, match='regular'):
        verify_payload(folder)


def test_manifest_path_escape_rejected(tmp_path):
    folder = payload(tmp_path)
    (folder/'manifest.json').write_text('{"../outside": "abc"}')
    with pytest.raises(ValueError, match='Unexpected'):
        verify_payload(folder)


def test_only_target_host_accepted(tmp_path):
    root=host(tmp_path)
    assert target_matches(root, 'aarch64')
    assert not target_matches(root, 'x86_64')
    (root/'etc/os-release').write_text('ID=ubuntu\nVERSION_ID=22.04')
    assert not target_matches(root, 'aarch64')


def test_no_flight_ready_claim_or_secrets(tmp_path):
    result=collect(host(tmp_path))
    assert result['target_profile_matches']
    assert result['flight_ready'] is False
    assert 'SECRET' not in json.dumps(result)
    assert 'not-collected' not in json.dumps(result)


def test_missing_host_is_reported(tmp_path):
    result=collect(tmp_path)
    assert not result['target_profile_matches']
    assert result['model'] is None
    assert result['temperatures'] == []


def test_temperatures_and_devices(tmp_path):
    zone=tmp_path/'sys/class/thermal/thermal_zone0';zone.mkdir(parents=True)
    (zone/'temp').write_text('55000');(zone/'type').write_text('cpu-thermal')
    (tmp_path/'dev').mkdir();(tmp_path/'dev/video0').touch()
    result=collect(tmp_path)
    assert result['temperatures'][0]['celsius']==55
    assert result['devices']['video']==['video0']
    (zone/'temp').write_text('broken')
    assert collect(tmp_path)['temperatures']==[]


def test_atomic_report_replacement(tmp_path):
    path=tmp_path/'latest.json'
    write_atomic(path, {'state':1});write_atomic(path, {'state':2})
    assert json.loads(path.read_text()) == {'state':2}
    assert path.stat().st_mode & 0o777 == 0o600
    assert not list(tmp_path.glob('.health-*'))
