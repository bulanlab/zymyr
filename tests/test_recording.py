from zymyr.recording import LessonRecording
from zymyr.core import Telemetry


def record():
    r=LessonRecording();r.begin('session')
    for i,(z,armed) in enumerate([(0,False),(.8,True),(0,False)]):
        t=i*.2
        r.sample(t,Telemetry(xyz=(0,0,z),received=t,valid=True,armed=armed,landed=not armed),.5)
    return r


def test_server_evidence_and_incomplete_run():
    r=record()
    assert r.report('01_first_takeoff','en',True)['status']=='passed'
    assert r.report('01_first_takeoff','en',False)['status']=='unassessable'


def test_failure_and_new_session():
    r=record();r.broken=True
    assert r.report('01_first_takeoff','en',True)['status']=='unassessable'
    r.begin('new');assert not r.samples and not r.markers and not r.broken


def test_stale_sample_is_sticky():
    r=record();r.sample(.6,Telemetry(received=0,valid=True),.5)
    r.sample(.8,Telemetry(received=.8,valid=True),.5)
    assert r.report('01_first_takeoff','en',True)['status']=='unassessable'


def test_gap_and_capacity():
    r=record();r.sample(2,Telemetry(received=2,valid=True),.5)
    assert r.report('01_first_takeoff','en',True)['status']=='unassessable'
    r.samples=[r.samples[0]]*10000
    r.sample(3,Telemetry(received=3,valid=True),.5)
    assert r.broken and len(r.samples)==10000


def test_marker_age_filter():
    r=record()
    for age in (-1,float('nan'),.6):r.observe(dict(id=1,age=age),.4)
    assert not r.markers
    r.observe(dict(id=1,age=.05),.4)
    assert abs(r.markers[0]['t']-.35)<1e-9
    r.observe(dict(id=1,age=.3),1.)  # slow simulation: still stamped at the observation time
    assert abs(r.markers[1]['t']-.7)<1e-9


def test_export_excludes_credential_and_is_detached():
    import json
    r=record();r.session='private-session-credential'
    r.command('command_started',dict(action='takeoff',time=.1))
    output=r.export()
    assert 'private-session-credential' not in json.dumps(output)
    output['samples'].clear()
    assert r.samples
    r.samples[0]['xyz'][0]=float('nan')
    assert r.export()['samples'][0]['xyz'][0] is None


def test_invalid_between_saved_samples_cannot_be_hidden():
    r=record()
    r.sample(.41,Telemetry(received=.41,valid=False),.5)
    r.sample(.6,Telemetry(received=.6,valid=True),.5)
    result=r.report('01_first_takeoff','en',True)
    assert result['status']=='unassessable'
    assert result['evidence_issues']==['INVALID_TELEMETRY']


def test_clock_reversal_is_not_silently_discarded():
    r=record()
    r.sample(.1,Telemetry(received=.1,valid=True),.5)
    assert r.report('01_first_takeoff','en',True)['status']=='unassessable'
    assert 'CLOCK_REVERSED' in r.export()['issues']


def test_overflow_and_gap_diagnostics():
    r=record()
    r.sample(2,Telemetry(received=2,valid=True),.5)
    assert 'SAMPLE_GAP' in r.export()['issues']
    r.markers=[dict(id=1,t=.2)]*1000
    r.observe(dict(id=1,age=0),2)
    assert 'MARKER_CAPACITY' in r.export()['issues']
    assert len(r.markers)==1000
    r.begin('next')
    assert not r.issues and not r.broken
