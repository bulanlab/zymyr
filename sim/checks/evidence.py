"""Validate independent observer coverage without importing ROS or PX4."""
import math


def flight_window(rows, started, ended, max_gap, minimum=1):
    """Reject stale, discontinuous or insufficient evidence for one flight."""
    if not all(math.isfinite(v) for v in (started, ended, max_gap)) or ended <= started or max_gap <= 0:
        raise AssertionError('Invalid observation window')
    window = [row for row in rows if started <= row[0] <= ended]
    if len(window) < minimum:
        raise AssertionError('Too few observations inside this flight window')
    times = [row[0] for row in window]
    if any(b <= a for a,b in zip(times,times[1:])):
        raise AssertionError('Observation times must strictly increase')
    gaps = [times[0]-started, ended-times[-1]] + [b-a for a,b in zip(times,times[1:])]
    if max(gaps) > max_gap:
        raise AssertionError('Observer coverage has a gap or stopped before completion')
    return window


MIN_RISE = 0.3          # unambiguous physical lift-off of the observed model
MAX_BODY_HEIGHT = 1.65  # independent bound above the 1.5 m geofence + 0.1 m allowance
MAX_XY = 1.7


def body_heights(window, body_offset):
    """Observed model origin -> body (base_link) height, the frame SDK commands use."""
    return [p[3] + body_offset for p in window]


def validate_truth(rows, started, ended, ground_z, *, body_offset, target_z, tolerance):
    """Independent Gazebo evidence that the commanded flight physically happened.

    The SDK's z is the body height above the floor, and the supervisor accepts
    arrival within ``tolerance``. The observer reports the model origin, which
    sits ``body_offset`` below base_link, so both are compared in body height.
    """
    window = flight_window(rows, started, ended, max_gap=.5, minimum=21)
    values = (ground_z, body_offset, target_z, tolerance)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values) or not (
            0 <= body_offset <= 1 and 0 < tolerance < target_z):
        raise AssertionError('Invalid independent position')
    if any(len(p)!=4 or not all(math.isfinite(v) for v in p) for p in window):
        raise AssertionError('Invalid independent position')
    heights = body_heights(window, body_offset)
    if max(p[3] for p in window) - ground_z < MIN_RISE:
        raise AssertionError('No independent evidence of takeoff')
    if max(heights) < target_z - tolerance:
        raise AssertionError('Independent body height never reached the commanded takeoff height')
    if max(heights) >= MAX_BODY_HEIGHT or any(abs(p[1])>=MAX_XY or abs(p[2])>=MAX_XY for p in window):
        raise AssertionError('Independent trajectory exceeded acceptance bounds')
    if abs(window[-1][3]-ground_z) > .1:
        raise AssertionError('No independent evidence of return to ground height')
    return window


def validate_gnss(rows, started, ended):
    window=flight_window(rows,started,ended,max_gap=2.)
    if any(type(row[1]) is not bool or row[1] for row in window):
        raise AssertionError('GNSS fused or invalid estimator flags')
    return window
