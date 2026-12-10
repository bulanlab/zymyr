"""Rubric tests use synthetic evidence, never claim real flight validation."""
from copy import deepcopy
import pytest
from zymyr.feedback import evaluate, MESSAGES


def evidence(points, marker=False):
    samples = [dict(t=0.,xyz=[0,0,0],valid=True,landed=True,armed=False)]
    for i, xyz in enumerate(points,1):
        samples.append(dict(t=i*.25,xyz=list(xyz),valid=True,landed=False,armed=True))
    final = points[-1]
    samples.append(dict(t=len(samples)*.25,xyz=[final[0],final[1],0],valid=True,landed=True,armed=False))
    return dict(complete=True,samples=samples,markers=[dict(id=1,t=samples[-2]['t'])] if marker else [])


@pytest.mark.parametrize('language', ['kk','ru','en'])
@pytest.mark.parametrize('lesson,points,marker', [
    ('01_first_takeoff',[(0,0,.8)],False),
    ('02_square',[(0,0,.8),(.6,0,.8),(.6,.6,.8),(0,.6,.8),(0,0,.8)],False),
    ('03_find_marker',[(0,0,.8),(.6,.6,.8)],True),
])
def test_success(lesson,points,marker,language):
    assert evaluate(lesson,evidence(points,marker),language)['status']=='passed'


@pytest.mark.parametrize('mutation', ['missing','gap','duplicate','reversed','nan','invalid','bool_time','no_start'])
def test_uncertain_evidence_never_passes(mutation):
    data=evidence([(0,0,.8)])
    if mutation=='missing':data['complete']=False
    if mutation=='gap':data['samples'][-1]['t']=3
    if mutation=='duplicate':data['samples'][1]['t']=0
    if mutation=='reversed':data['samples'].reverse()
    if mutation=='nan':data['samples'][1]['xyz'][0]=float('nan')
    if mutation=='invalid':data['samples'][1]['valid']=False
    if mutation=='bool_time':data['samples'][1]['t']=True
    if mutation=='no_start':data['samples'].pop(0)
    assert evaluate('01_first_takeoff',data)['status']=='unassessable'


def test_square_requires_order_and_return():
    data=evidence([(0,0,.8),(.6,0,.8),(.6,.6,.8),(0,.6,.8)])
    result=evaluate('02_square',data)
    assert result['code']=='square' and result['reached']==3
    data=evidence([(0,0,.8),(0,.6,.8),(.6,.6,.8),(.6,0,.8),(0,0,.8)])
    assert evaluate('02_square',data)['status']=='incomplete'


@pytest.mark.parametrize('change',['wrong_id','missing','wrong_landing','future','ground_only'])
def test_marker_evidence_is_required(change):
    data=evidence([(0,0,.8),(.6,.6,.8)],True)
    if change=='wrong_id':data['markers'][0]['id']=7
    if change=='missing':data['markers']=[]
    if change=='wrong_landing':data['samples'][-1]['xyz']=[0,0,0]
    if change=='future':data['markers'][0]['t']=100
    if change=='ground_only':data['markers'][0]['t']=data['samples'][-1]['t']
    assert evaluate('03_find_marker',data)['status']!='passed'


def test_landing_and_no_mutation():
    data=evidence([(0,0,.8)])
    data['samples'][-1]['armed']=True
    before=deepcopy(data)
    assert evaluate('01_first_takeoff',data)['code']=='landing'
    assert data==before


def test_landing_is_judged_against_grounded_start_height():
    # Real SITL evidence: the body rests 0.22 m above the marker plane before and after.
    data=evidence([(0,0,.8)])
    for s in (data['samples'][0],data['samples'][-1]):
        s['xyz'][2]=.22
    assert evaluate('01_first_takeoff',data)['status']=='passed'
    data['samples'][-1]['xyz'][2]=.5  # "landed" flag while still well above the start
    assert evaluate('01_first_takeoff',data)['code']=='landing'


def test_takeoff_is_vertical_from_the_actual_start():
    # Start 9 cm off the tag; the vertical climb sits 0.13 m from (0, 0, 0.8) at z 0.72.
    data=evidence([(.09,-.04,.72),(.6,0,.8),(.6,.6,.8),(0,.6,.8),(0,0,.8)])
    data['samples'][0]['xyz']=[.09,-.04,0]
    assert evaluate('02_square',data)['status']=='passed'
    data=evidence([(.4,.4,.8),(.6,0,.8),(.6,.6,.8),(0,.6,.8),(0,0,.8)])
    data['samples'][0]['xyz']=[.09,-.04,0]
    assert evaluate('02_square',data)['status']!='passed'  # sideways first is not a takeoff


def test_no_takeoff_and_malformed_input():
    assert evaluate('01_first_takeoff',evidence([(0,0,.2)]))['code']=='takeoff'
    for value in (None,{},[],{'complete':True,'samples':[None,None]}):
        assert evaluate('01_first_takeoff',value)['status']=='unassessable'
    with pytest.raises(ValueError):evaluate('unknown',{})
    with pytest.raises(ValueError):evaluate('01_first_takeoff',{},'unknown')
    assert all(len(texts)==3 and all(texts) for texts in MESSAGES.values())
