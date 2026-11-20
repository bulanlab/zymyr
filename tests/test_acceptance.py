"""Verify evidence gating without pretending to run Docker or SITL."""
import xml.etree.ElementTree as ET
import pytest
from tools.run_acceptance import check_junit, run_stage


def evidence(tmp_path):
    root=ET.Element('testsuites');suite=ET.SubElement(root,'testsuite')
    names=['test_mission['+name+']' for name in ('takeoff_land','square','marker_route','find_marker')]
    names+=['test_client_loss_requests_landing','test_outside_target_is_rejected','test_missing_marker_ends_with_landing']
    for name in names:ET.SubElement(suite,'testcase',classname='sim.checks.test_missions',name=name)
    for lesson in ('01_first_takeoff','02_square','03_find_marker'):
        ET.SubElement(suite,'testcase',classname='lessons.'+lesson+'.test_'+lesson,name='test_reference_lesson')
    path=tmp_path/'sitl.xml';ET.ElementTree(root).write(path)
    return path,root,suite


def test_all_required_cases(tmp_path):
    path,_,_=evidence(tmp_path)
    assert check_junit(path)==10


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
