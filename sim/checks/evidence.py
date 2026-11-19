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


def validate_truth(rows, started, ended, ground_z):
    window = flight_window(rows, started, ended, max_gap=.5, minimum=21)
    if not math.isfinite(ground_z) or any(len(p)!=4 or not all(math.isfinite(v) for v in p) for p in window):
        raise AssertionError('Invalid independent position')
    if max(p[3] for p in window) <= ground_z+.5:
        raise AssertionError('No independent evidence of takeoff')
    if max(p[3] for p in window) >= 1.65 or any(abs(p[1])>=1.7 or abs(p[2])>=1.7 for p in window):
        raise AssertionError('Independent trajectory exceeded acceptance bounds')
    if abs(window[-1][3]-ground_z) > .1:
        raise AssertionError('No independent evidence of return to ground height')
    return window


def validate_gnss(rows, started, ended):
    window=flight_window(rows,started,ended,max_gap=2.)
    if any(type(row[1]) is not bool or row[1] for row in window):
        raise AssertionError('GNSS fused or invalid estimator flags')
    return window
