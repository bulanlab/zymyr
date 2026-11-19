"""Run real SITL checks and retain evidence. Never selects TestBackend."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def check_junit(path):
    """Require every currently specified SITL case, not just a zero exit code."""
    root = ET.parse(path).getroot()
    cases = list(root.iter('testcase'))
    expected = {
        ('sim.checks.test_missions', 'test_mission['+name+']')
        for name in ('takeoff_land','square','marker_route','find_marker')
    }
    expected |= {('sim.checks.test_missions', name) for name in (
        'test_client_loss_requests_landing','test_outside_target_is_rejected',
        'test_missing_marker_ends_with_landing')}
    expected |= {('lessons.'+lesson+'.test_'+lesson, 'test_reference_lesson') for lesson in (
        '01_first_takeoff','02_square','03_find_marker')}
    actual = {(case.get('classname'), case.get('name')) for case in cases}
    bad = [case.get('name') for case in cases
           if any(case.find(tag) is not None for tag in ('failure','error','skipped'))]
    if expected-actual or bad:
        raise ValueError('Missing cases: '+repr(sorted(expected-actual))+'; failed/skipped: '+repr(bad))
    return len(cases)


def run_stage(command, output, cwd=ROOT):
    with output.open('wb') as log:
        result = subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=False)
    if result.returncode:
        raise RuntimeError('Command failed; see '+output.name+' (exit '+str(result.returncode)+')')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-build', action='store_true', help='Reuse an already built image; record this explicitly')
    args = parser.parse_args()
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64','amd64'):
        parser.error('Acceptance requires Linux amd64; do not substitute emulation or the test backend')
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    destination = ROOT/'artifacts'/'acceptance'/run_id
    logs = destination/'sim'
    logs.mkdir(parents=True)
    override = destination/'compose.override.json'
    override.write_text(json.dumps({'services':{'sim':{'volumes':[str(logs)+':/opt/zymyr/logs']}}}))
    compose = ['docker','compose','-f',str(ROOT/'compose.yaml'),'-f',str(override)]
    report = dict(run_id=run_id, platform=platform.platform(), architecture=platform.machine(),
                  build_skipped=args.skip_build, status='incomplete', scope='Automated SITL only; manual gates remain',
                  commands=[], tests=None)
    # Source fingerprint without environment variables, usernames or credentials.
    report['source_sha256'] = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for directory in ('sdk','ros2','sim','lessons','examples','config','tools','tests')
        for p in (ROOT/directory).rglob('*') if p.is_file() and not {'__pycache__','build','dist','.venv','node_modules','.pytest_cache'}.intersection(p.parts)
        and not any(part.endswith('.egg-info') for part in p.parts)}
    for name in ('compose.yaml','pytest.ini','.dockerignore'):
        report['source_sha256'][name]=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
    try:
        stages = [('docker-version',['docker','version']),('compose-version',['docker','compose','version']),
                  ('configuration',compose+['config','--quiet'])]
        if not args.skip_build:
            stages.append(('build',compose+['build','sim']))
        stages += [('image',compose+['images','--format','json']),
                   ('sitl',compose+['run','--rm','-T','sim','python3','-m','pytest','-m','sitl','-v',
                     '--junitxml=/opt/zymyr/logs/sitl.xml'])]
        for name,command in stages:
            report['commands'].append(command)
            run_stage(command,destination/(name+'.log'))
        report['tests'] = check_junit(logs/'sitl.xml')
        report['status'] = 'automated_checks_passed'
    except (OSError,RuntimeError,ValueError,ET.ParseError) as error:
        report['status']='failed'
        report['error']=str(error)
    finally:
        (destination/'result.json').write_text(json.dumps(report,indent=2))
        print(destination)
    return 0 if report['status']=='automated_checks_passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
