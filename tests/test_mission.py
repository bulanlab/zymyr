import ast
import pytest
from zymyr.core import FlightError, Limits
from zymyr.mission import compile_mission


def mission(middle=None):
    return [{'action':'takeoff','z':.8}] + (middle or []) + [{'action':'land'}]


def test_export_is_valid_python_and_has_no_credentials():
    result=compile_mission(mission([{'action':'navigate','x':.5,'y':0,'z':.8,'speed':.3},
                                    {'action':'set_yaw','yaw':1.57},
                                    {'action':'set_led','color':'green'}]))
    ast.parse(result['python'])
    assert 'with Drone() as drone:' in result['python']
    assert 'token' not in result['python']
    assert len(result['steps'])==5


@pytest.mark.parametrize('steps', [
 [], [{'action':'land'}], [{'action':'land'},{'action':'takeoff','z':.8}],
 mission([{'action':'land'}]), mission([{'action':'takeoff','z':.8}]),
 mission([{'action':'exec','code':'print(1)'}]),
 mission([{'action':'set_led','color':"red'); import os; #"}]),
 mission([{'action':'set_led','color':'red','extra':True}]),
 mission([{'action':'navigate','x':2,'y':0,'z':.8,'speed':.3}]),
 mission([{'action':'navigate','x':0,'y':0,'z':.1,'speed':.3}]),
 mission([{'action':'navigate','x':0,'y':0,'z':.8,'speed':.6}]),
 [{'action':'takeoff','z':True},{'action':'land'}],
 [{'action':'takeoff','z':float('nan')},{'action':'land'}],
 mission([{'action':'set_yaw','yaw':float('inf')}]),
 mission([{'action':'set_led','color':'green'}]*99)])
def test_invalid_missions_rejected(steps):
    with pytest.raises(FlightError):
        compile_mission(steps)


def test_current_teacher_limits_apply():
    with pytest.raises(FlightError):
        compile_mission(mission(), Limits(height=.5))


def test_generated_calls_match_normalized_plan():
    result=compile_mission(mission([{'action':'set_led','color':'blue'}]))
    tree=ast.parse(result['python'])
    calls=tree.body[1].body
    for node,step in zip(calls,result['steps']):
        assert node.value.func.attr == step['action']
        assert {arg.arg:ast.literal_eval(arg.value) for arg in node.value.keywords} == {
            k:v for k,v in step.items() if k!='action'}


def test_marker_compilation():
    from zymyr.mission import compile_mission
    steps=[dict(action='takeoff',z=.8),dict(action='find_marker',id=1),dict(action='land')]
    assert 'drone.find_marker(id=1)' in compile_mission(steps)['python']
    for value in (-1,50,True,1.5,'1'):
        steps[1]['id']=value
        with pytest.raises(FlightError):compile_mission(steps)


def test_error_identifies_exact_step():
    steps=[dict(action='takeoff',z=.8),dict(action='navigate',x=9,y=0,z=.8,speed=.3),dict(action='land')]
    with pytest.raises(FlightError) as caught:
        compile_mission(steps)
    assert caught.value.code=='GEOFENCE'
    assert caught.value.step_index==1
    steps[1]=dict(action='find_marker',id=50)
    with pytest.raises(FlightError) as caught:
        compile_mission(steps)
    assert caught.value.step_index==1
