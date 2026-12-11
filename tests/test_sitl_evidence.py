"""Synthetic adversarial checks for SITL evidence validators, not simulated flights."""
import functools
import pytest
from sim.checks.evidence import flight_window, validate_truth, validate_gnss

# Observed model origin rests at 0.0; base_link is 0.24 above it (pinned x500 geometry).
truth = functools.partial(validate_truth, body_offset=.24, target_z=.8, tolerance=.12)


def trajectory(peak=.56):
    """Model-origin heights: ground 0.0, climb to peak (body = peak + 0.24), land."""
    return [(i*.1,0,0,peak if 3<=i<=17 else 0.) for i in range(21)]


def test_valid_covered_flight():
    assert len(truth(trajectory(),0,2,0.))==21
    assert validate_gnss([(0,False),(1,False),(2,False)],0,2)


def test_arrival_within_supervisor_tolerance_is_accepted():
    # Real SITL run 38d7d1d: model rose 0.481 m; body reached 0.708 m >= 0.8 - 0.12.
    assert truth(trajectory(.468+.013),0,2,0.)


def test_body_below_commanded_height_fails_even_after_clear_rise():
    with pytest.raises(AssertionError,match='commanded takeoff height'):
        truth(trajectory(.40),0,2,0.)  # body 0.64 < 0.68


def test_small_hop_is_not_takeoff_evidence():
    with pytest.raises(AssertionError,match='takeoff'):truth(trajectory(.2),0,2,0.)


def test_body_above_bound_fails():
    with pytest.raises(AssertionError,match='bounds'):truth(trajectory(1.45),0,2,0.)  # body 1.69


@pytest.mark.parametrize('rows', [[(-3,False),(-2,False)],[(0,False)],[(0,False),(1,True),(2,False)]])
def test_old_stopped_or_fused_gnss_does_not_pass(rows):
    with pytest.raises(AssertionError):validate_gnss(rows,0,4)


def test_independent_landing_required():
    rows=trajectory();rows[-1]=(2,0,0,.8)
    with pytest.raises(AssertionError,match='ground'):truth(rows,0,2,0.)


def test_stream_stopping_and_intermediate_gap_fail():
    with pytest.raises(AssertionError):truth(trajectory(),0,3,0.)
    rows=trajectory();rows[5:12]=[]
    with pytest.raises(AssertionError):flight_window(rows,0,2,.5)


def test_stationary_or_nonfinite_positions_fail():
    rows=[(i*.1,0,0,0.) for i in range(21)]
    with pytest.raises(AssertionError,match='takeoff'):truth(rows,0,2,0.)
    rows=trajectory();rows[10]=(1,0,0,float('nan'))
    with pytest.raises(AssertionError,match='Invalid'):truth(rows,0,2,0.)


@pytest.mark.parametrize('kwargs', [dict(body_offset=float('nan')), dict(body_offset=-.1), dict(body_offset=2.),
                                    dict(tolerance=0), dict(tolerance=.9), dict(target_z=float('inf'))])
def test_invalid_geometry_or_contract_fails(kwargs):
    args=dict(body_offset=.24, target_z=.8, tolerance=.12); args.update(kwargs)
    with pytest.raises(AssertionError,match='Invalid'):validate_truth(trajectory(),0,2,0.,**args)


def test_duplicate_time_and_out_of_bounds_fail():
    rows=trajectory();rows[10]=rows[9]
    with pytest.raises(AssertionError):truth(rows,0,2,0.)
    rows=trajectory();rows[10]=(1,2,0,.56)
    with pytest.raises(AssertionError):truth(rows,0,2,0.)
