import importlib.util
import subprocess
from types import SimpleNamespace
from pathlib import Path
spec=importlib.util.spec_from_file_location('wait_imu', Path(__file__).resolve().parents[1]/'sim/container/wait_imu.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_no_or_zero_sample():
    for text in ('never published','timestamp: 0\ndevice_id: 123','timestamp: 1\ndevice_id: 0'):
        assert m.sample_timestamp(text) is None

def test_samples_must_advance_on_both_channels():
    now=[0]; calls=[]
    def run(args,**kwargs):
        calls.append(args[1]);stamp=100+int(now[0]*1000)
        return SimpleNamespace(returncode=0,stdout=f'timestamp: {stamp}\ndevice_id: 123')
    assert m.wait_imu('listener',1,run=run,clock=lambda:now[0],sleep=lambda n:now.__setitem__(0,now[0]+n))
    assert calls==['sensor_accel','sensor_gyro']*2

def test_stale_or_missing_channel_times_out():
    for missing in (True,False):
        now=[0]
        def run(args,**kwargs):
            text='never published' if missing and args[1]=='sensor_gyro' else 'timestamp: 100\ndevice_id: 123'
            return SimpleNamespace(returncode=0,stdout=text)
        assert not m.wait_imu('listener',.3,run=run,clock=lambda:now[0],sleep=lambda n:now.__setitem__(0,now[0]+n))

def test_listener_failure_is_not_success():
    now=[0]
    def run(args,**kwargs):
        raise subprocess.TimeoutExpired(args,kwargs['timeout'])
    assert not m.wait_imu('listener',.3,run=run,clock=lambda:now[0],sleep=lambda n:now.__setitem__(0,now[0]+n))
