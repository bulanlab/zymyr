"""Synthetic adversarial checks for SITL evidence validators, not simulated flights."""
import pytest
from sim.checks.evidence import flight_window, validate_truth, validate_gnss


def trajectory():
    return [(i*.1,0,0,.2+(.8 if 3<=i<=17 else 0)) for i in range(21)]


def test_valid_covered_flight():
    assert len(validate_truth(trajectory(),0,2,.2))==21
    assert validate_gnss([(0,False),(1,False),(2,False)],0,2)


@pytest.mark.parametrize('rows', [[(-3,False),(-2,False)],[(0,False)],[(0,False),(1,True),(2,False)]])
def test_old_stopped_or_fused_gnss_does_not_pass(rows):
    with pytest.raises(AssertionError):validate_gnss(rows,0,4)


def test_independent_landing_required():
    rows=trajectory();rows[-1]=(2,0,0,1.)
    with pytest.raises(AssertionError,match='ground'):validate_truth(rows,0,2,.2)


def test_stream_stopping_and_intermediate_gap_fail():
    with pytest.raises(AssertionError):validate_truth(trajectory(),0,3,.2)
    rows=trajectory();rows[5:12]=[]
    with pytest.raises(AssertionError):flight_window(rows,0,2,.5)


def test_stationary_or_nonfinite_positions_fail():
    rows=[(i*.1,0,0,.2) for i in range(21)]
    with pytest.raises(AssertionError,match='takeoff'):validate_truth(rows,0,2,.2)
    rows=trajectory();rows[10]=(1,0,0,float('nan'))
    with pytest.raises(AssertionError,match='Invalid'):validate_truth(rows,0,2,.2)


def test_duplicate_time_and_out_of_bounds_fail():
    rows=trajectory();rows[10]=rows[9]
    with pytest.raises(AssertionError):validate_truth(rows,0,2,.2)
    rows=trajectory();rows[10]=(1,2,0,1.)
    with pytest.raises(AssertionError):validate_truth(rows,0,2,.2)
