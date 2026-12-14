"""Verify evidence gating without pretending to run Docker or SITL."""
import xml.etree.ElementTree as ET
import pytest
from tools.run_acceptance import check_junit, run_stage


def evidence(tmp_path):
    root=ET.Element('testsuites');suite=ET.SubElement(root,'testsuite')
    names=['test_mission['+name+']' for name in ('takeoff_land','square','marker_route','find_marker')]
    names+=['test_client_loss_requests_landing','test_outside_target_is_rejected','test_missing_marker_ends_with_landing']
    for name in names:ET.SubElement(suite,'testcase',classname='sim.checks.test_missions',name=name)
    for name in ('test_m01_frames_yaw_and_vision_latency','test_m06_led_changes_gazebo_marker',
                 'test_photo_and_video_latency','test_m09_speed_braking_height_and_wall_margin',
                 'test_m08_interrupted_and_empty_attempts_never_pass',
                 'test_m02_lost_camera_observations_are_not_used_as_fresh',
                 'test_m05_manual_takeover_is_not_overridden','test_m04_empty_battery_on_ground_and_in_air',
                 'test_m03_supervisor_loss_px4_lands_on_its_own'):
        ET.SubElement(suite,'testcase',classname='sim.checks.test_safety',name=name)
    ET.SubElement(suite,'testcase',classname='sim.checks.test_student_api',name='test_m10_student_ros2_api')
    ET.SubElement(suite,'testcase',classname='sim.checks.test_readiness',name='test_m11_preflight_and_first_flight_stage')
    for lesson in ('01_first_takeoff','02_square','03_find_marker','04_patrol','05_marker_tour'):
        ET.SubElement(suite,'testcase',classname='lessons.'+lesson+'.test_'+lesson,name='test_reference_lesson')
    path=tmp_path/'sitl.xml';ET.ElementTree(root).write(path)
    return path,root,suite


def test_all_required_cases(tmp_path):
    path,_,_=evidence(tmp_path)
    assert check_junit(path)==23


@pytest.mark.parametrize('condition',['skipped','failure','error','missing'])
def test_incomplete_suite_never_passes(tmp_path,condition):
    path,root,suite=evidence(tmp_path)
    if condition=='missing':suite.remove(suite[0])
    else:ET.SubElement(suite[0],condition)
    ET.ElementTree(root).write(path)
    with pytest.raises(ValueError):check_junit(path)


def test_empty_and_corrupt_reports(tmp_path):
    path=tmp_path/'report.xml';path.write_text('<testsuites/>')
    with pytest.raises(ValueError):check_junit(path)
    path.write_text('incomplete')
    with pytest.raises(ET.ParseError):check_junit(path)


def test_failed_command_retains_log(tmp_path):
    import sys
    path=tmp_path/'failed.log'
    with pytest.raises(RuntimeError):
        run_stage([sys.executable,'-c','print("diagnostic");raise SystemExit(7)'],path)
    assert 'diagnostic' in path.read_text()


def test_stage_output_is_streamed_and_preserved(tmp_path, capsys):
    import sys
    path=tmp_path/'stream.log'
    run_stage([sys.executable, '-c',
               'import sys;print("stdout");print("stderr", file=sys.stderr)'], path)
    assert 'stdout' in capsys.readouterr().out
    assert 'stdout' in path.read_text() and 'stderr' in path.read_text()


def test_hung_stage_times_out_and_keeps_partial_evidence(tmp_path):
    import sys
    import time
    path=tmp_path/'hung.log'
    started=time.monotonic()
    with pytest.raises(RuntimeError, match='exceeded'):
        run_stage([sys.executable, '-u', '-c',
                   'import time;print("started");time.sleep(60)'], path, timeout=.5)
    assert time.monotonic()-started < 8
    assert 'started' in path.read_text()


def test_acceptance_scopes_collection_to_flight_suites(tmp_path, monkeypatch):
    import json
    import sys
    from tools import run_acceptance as runner
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner.platform, 'system', lambda: 'Linux')
    monkeypatch.setattr(runner.platform, 'machine', lambda: 'x86_64')
    monkeypatch.setattr(sys, 'argv', ['run_acceptance', '--skip-build'])
    for name in ('compose.yaml', 'pytest.ini', '.dockerignore'):
        (tmp_path/name).write_text('')
    calls=[]
    def stage(command, output, **kwargs):
        calls.append(command)
        if output.stem == 'sitl':
            source, _, _ = evidence(output.parent/'sim')
            assert source.exists()
    monkeypatch.setattr(runner, 'run_stage', stage)
    monkeypatch.setattr(runner, 'run_web', lambda *a, **k: dict(final_on_ground=True))
    assert runner.main() == 0
    command=calls[-1]
    start=command.index('pytest')+1
    assert command[start:start+2] == ['sim/checks', 'lessons']
    assert '-x' in command and '--capture=tee-sys' in command
    report=json.loads(next(tmp_path.rglob('result.json')).read_text())
    assert report['tests'] == 23
    assert report['status'] == 'automated_checks_passed'


def test_overall_deadline_preserves_failed_report(tmp_path, monkeypatch):
    import json
    import sys
    from tools import run_acceptance as runner
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner.platform, 'system', lambda: 'Linux')
    monkeypatch.setattr(runner.platform, 'machine', lambda: 'x86_64')
    monkeypatch.setattr(sys, 'argv', ['run_acceptance'])
    for name in ('compose.yaml', 'pytest.ini', '.dockerignore'):
        (tmp_path/name).write_text('')
    now=[0.]
    monkeypatch.setattr(runner.time, 'monotonic', lambda: now[0])
    calls=[]
    def stage(command, output, *, timeout):
        calls.append((output.stem, timeout))
        # Model elapsed time outside the subprocess as well as inside it.
        now[0] += 2700
    monkeypatch.setattr(runner, 'run_stage', stage)
    monkeypatch.setattr(runner, 'run_web', lambda *a, **k: dict(final_on_ground=True))
    assert runner.main() == 1
    assert [name for name, _ in calls] == ['docker-version', 'compose-version', 'configuration']
    report=json.loads(next(tmp_path.rglob('result.json')).read_text())
    assert report['status'] == 'failed'
    assert report['tests'] is None
    assert 'Overall acceptance time budget' in report['error']
