"""Run real SITL checks and retain evidence. Never selects TestBackend."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import os
import secrets
import selectors
import signal
import sys
import time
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
    # Frames, failures and interfaces (docs/acceptance/START_HERE.ru.md M01-M09, P07 photo).
    expected |= {('sim.checks.test_safety', name) for name in (
        'test_m01_frames_yaw_and_vision_latency','test_m06_led_changes_gazebo_marker',
        'test_photo_and_video_latency','test_m09_speed_braking_height_and_wall_margin',
        'test_m08_interrupted_and_empty_attempts_never_pass',
        'test_m02_lost_camera_observations_are_not_used_as_fresh',
        'test_m05_manual_takeover_is_not_overridden','test_m04_empty_battery_on_ground_and_in_air',
        'test_m03_supervisor_loss_px4_lands_on_its_own')}
    expected |= {('sim.checks.test_student_api', 'test_m10_student_ros2_api'),
                 ('sim.checks.test_readiness', 'test_m11_preflight_and_first_flight_stage')}
    expected |= {('lessons.'+lesson+'.test_'+lesson, 'test_reference_lesson') for lesson in (
        '01_first_takeoff','02_square','03_find_marker','04_patrol','05_marker_tour')}
    actual = {(case.get('classname'), case.get('name')) for case in cases}
    bad = [case.get('name') for case in cases
           if any(case.find(tag) is not None for tag in ('failure','error','skipped'))]
    if expected-actual or bad:
        raise ValueError('Missing cases: '+repr(sorted(expected-actual))+'; failed/skipped: '+repr(bad))
    return len(cases)


def run_stage(command, output, cwd=ROOT, timeout=120, env=None):
    """Tee raw evidence to disk and CI, with time left for artifact upload."""
    print("Starting "+output.stem+" (limit "+str(timeout)+"s)", flush=True)
    started = time.monotonic()
    with output.open('wb') as log, subprocess.Popen(
            command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            start_new_session=True, env=env) as process:
        completed = False
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while selector.get_map():
                    if time.monotonic()-started >= timeout:
                        raise RuntimeError(output.stem+" exceeded "+str(timeout)+"s; see "+output.name)
                    for key, _ in selector.select(timeout=.2):
                        chunk = os.read(key.fileobj.fileno(), 65536)
                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue
                        log.write(chunk)
                        log.flush()
                        sys.stdout.write(chunk.decode('utf-8', errors='replace'))
                        sys.stdout.flush()
            remaining = max(.01, timeout-(time.monotonic()-started))
            try:
                code = process.wait(timeout=remaining)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError(output.stem+" exceeded "+str(timeout)+"s") from error
            if code:
                raise RuntimeError('Command failed; see '+output.name+' (exit '+str(code)+')')
            completed = True
        finally:
            if not completed:
                # Descendants can retain stdout after their parent exits.
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                finally:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
    print("Finished "+output.stem, flush=True)


PLAYWRIGHT_IMAGE = 'mcr.microsoft.com/playwright:v1.62.1-noble'


def run_web(compose, logs, destination, run_id, timeout):
    """M07: the browser editor against the real PX4 service.

    The SITL stack runs in one container (sim/checks/web_hold.py keeps it up and records
    Gazebo's pose); a Playwright container joins its network namespace, so the service
    stays bound to loopback and no port is published. The token is passed through the
    environment only, never on a command line that is stored in the report.
    """
    started = time.monotonic()
    web = logs/'web'
    web.mkdir(parents=True, exist_ok=True)   # owned by this user so 'done' can be created
    env = dict(os.environ, ZYMYR_TOKEN=secrets.token_hex(32))
    name = 'zymyr-web-'+run_id.lower()
    stack = compose+['run','--rm','-T','--name',name,'-e','ZYMYR_TOKEN','sim','python3','-m','sim.checks.web_hold']
    with (destination/'web-stack.log').open('wb') as log:
        holder = subprocess.Popen(stack, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=env,
                                  start_new_session=True)
        try:
            while not (web/'ready').exists():
                if holder.poll() is not None:
                    raise RuntimeError('SITL stack for the browser check exited early; see web-stack.log')
                if time.monotonic()-started > 600:
                    raise RuntimeError('SITL stack for the browser check was not ready in 600s')
                time.sleep(1)
            browser = ['docker','run','--rm','--network','container:'+name,'-e','ZYMYR_TOKEN',
                       '-e','ZYMYR_URL=http://127.0.0.1:8080','-e','ZYMYR_WEB_OUT=/out',
                       '-v',str(ROOT/'web'/'tests')+':/tests:ro','-v',str(web)+':/out',
                       PLAYWRIGHT_IMAGE,'bash','-c',
                       'cd /tmp && npm install --silent --no-audit --no-fund playwright@1.62.1 '
                       '&& NODE_PATH=/tmp/node_modules node /tests/editor_sitl.cjs']
            run_stage(browser, destination/'web.log', timeout=max(60, timeout-(time.monotonic()-started)), env=env)
        finally:
            (web/'done').touch()
            # The container still collects logs after the check (several minutes).
            try:
                code = holder.wait(timeout=900)
            except subprocess.TimeoutExpired:
                os.killpg(holder.pid, signal.SIGTERM)
                code = holder.wait(timeout=30)
    summary_path = web/'truth-summary.json'
    if not summary_path.exists():
        raise RuntimeError('Independent Gazebo check of the browser session wrote no summary '
                           '(container exit %s); see web-stack.log' % code)
    summary = json.loads(summary_path.read_text())
    if not (summary.get('flights_seen') and summary.get('final_on_ground') and summary.get('final_still')):
        raise RuntimeError('Independent Gazebo check of the browser session failed: '+json.dumps(summary))
    summary['container_exit'] = code
    return summary


def interrupted(signum, frame):
    raise RuntimeError("Acceptance interrupted by signal "+str(signum))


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
    deadline = time.monotonic()+130*60
    previous_term = signal.signal(signal.SIGTERM, interrupted)
    previous_int = signal.signal(signal.SIGINT, interrupted)
    try:
        stages = [('docker-version',['docker','version']),('compose-version',['docker','compose','version']),
                  ('configuration',compose+['config','--quiet'])]
        if not args.skip_build:
            stages.append(('build',compose+['build','sim']))
        stages += [('image',compose+['images','--format','json']),
                   ('sitl',compose+['run','--rm','-T','sim','python3','-m','pytest','sim/checks','lessons','-m','sitl','-v','-x','--capture=tee-sys',
                     '--junitxml=/opt/zymyr/logs/sitl.xml'])]
        for name,command in stages:
            report['commands'].append(command)
            report['stage'] = name
            (destination/'result.json').write_text(json.dumps(report,indent=2))
            # Total stage budgets leave room inside the Actions job for startup and
            # artifact upload; no flight acceptance is skipped. Ten real missions at
            # CPU-only real-time factors of 0.15-0.3 need ~15-25 minutes.
            timeout = min({'build': 2400, 'sitl': 3600}.get(name, 120),
                          deadline-time.monotonic())
            if timeout <= 0:
                raise RuntimeError('Overall acceptance time budget exhausted before '+name)
            run_stage(command,destination/(name+'.log'), timeout=timeout)
        report['tests'] = check_junit(logs/'sitl.xml')
        report['stage'] = 'web'
        (destination/'result.json').write_text(json.dumps(report,indent=2))
        report['web'] = run_web(compose, logs, destination, run_id,
                                min(2400, deadline-time.monotonic()))
        report['status'] = 'automated_checks_passed'
    except (OSError,RuntimeError,ValueError,ET.ParseError) as error:
        report['status']='failed'
        report['error']=str(error)
        print('ACCEPTANCE FAILED:', error, flush=True)
        stack_log = destination/'web-stack.log'
        if report.get('stage') == 'web' and stack_log.exists():
            print(stack_log.read_text(errors='replace')[-6000:], flush=True)
    finally:
        signal.signal(signal.SIGTERM, previous_term)
        signal.signal(signal.SIGINT, previous_int)
        (destination/'result.json').write_text(json.dumps(report,indent=2))
        print(destination)
    return 0 if report['status']=='automated_checks_passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
