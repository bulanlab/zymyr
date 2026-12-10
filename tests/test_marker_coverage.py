"""The floor map must keep a whole marker in the downward camera's view along every
example/lesson path, or external vision drops out mid-flight and EKF2 resets its frame.

Geometry only (pinned SITL camera: 640x480, horizontal FOV 1.6 rad, mounted 0.10 m
below base_link). It is not a rendering or detection test.
"""
import itertools
import json
import math
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
MAP = json.loads((ROOT / "config/markers.json").read_text())["markers"]
HFOV, WIDTH, HEIGHT = 1.6, 640, 480
CAMERA_BELOW_BODY = 0.10
MISSION_Z = 0.8
MARGIN = 0.9  # use 90 % of the footprint; detectors need whole, not clipped, borders


def half_footprint(camera_height):
    """Conservative half-size: the narrower image axis, valid for any image orientation."""
    tan_v = math.tan(HFOV / 2) * HEIGHT / WIDTH
    return camera_height * tan_v * MARGIN


def whole_markers_visible(x, y, camera_height):
    half = half_footprint(camera_height)
    return [m["id"] for m in MAP
            if abs(m["x"] - x) + m["size"] / 2 <= half and abs(m["y"] - y) + m["size"] / 2 <= half]


def segment(a, b, step=0.02):
    length = math.dist(a, b)
    count = max(1, int(length / step))
    return [(a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count) for i in range(count + 1)]


PATHS = {
    "takeoff_land": [(0, 0)],
    "square": [(0, 0), (.6, 0), (.6, .6), (0, .6), (0, 0)],
    "marker_route": [(0, 0), (.6, .6), (-.6, .6), (-.6, -.6), (0, 0)],
    "find_marker": [(0, 0), (.6, 0), (.6, .6), (-.6, .6), (-.6, -.6), (.6, -.6), (.6, .6)],
}


@pytest.mark.parametrize("name", sorted(PATHS))
def test_whole_marker_in_view_along_mission_path(name):
    camera = MISSION_Z - CAMERA_BELOW_BODY
    waypoints = PATHS[name]
    points = [p for a, b in zip(waypoints, waypoints[1:]) for p in segment(a, b)] or waypoints
    blind = [p for p in points if not whole_markers_visible(*p, camera)]
    assert not blind, f"{name}: no whole marker in view at {blind[:3]}"


def test_takeoff_and_landing_points_stay_covered_while_climbing():
    # Stops used by the missions; covered from 0.3 m camera height to mission height.
    for x, y in {(0, 0), (.6, .6), (.6, 0), (-.6, -.6), (.6, -.6)}:
        for height in (0.3, 0.4, 0.5, 0.6, 0.7):
            assert whole_markers_visible(x, y, height), (x, y, height)


@pytest.mark.parametrize("corner", [(.6, .6), (-.6, .6), (-.6, -.6), (.6, -.6)])
def test_climb_from_a_drifted_corner_keeps_several_markers_in_view(corner):
    """Run f0af720+: a takeoff 4-5 cm off a corner lost every tag mid-climb with only the
    single small corner tag to start from. Corner clusters keep a multi-tag fix."""
    for dx, dy in [(0, 0), (.05, 0), (-.05, 0), (0, .05), (0, -.05), (-.035, .035), (.035, -.035)]:
        x, y = corner[0] + dx, corner[1] + dy
        for camera in (0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7):
            assert len(whole_markers_visible(x, y, camera)) >= 2, (corner, dx, dy, camera)


GROUND_CAMERA_HEIGHT = 0.227 - CAMERA_BELOW_BODY  # body rests 0.227 m above the floor


@pytest.mark.parametrize("spot", [(0, 0), (.6, .6), (.6, -.6), (-.6, .6), (-.6, -.6)])
def test_landing_spots_keep_a_marker_in_view_from_the_ground(spot):
    """Readiness before the next takeoff needs a camera fix while still on the ground."""
    # Corner tags are small: a real SITL landing at (0.6, 0.6) drifted ~4.5 cm (run 4ee67fd).
    # The 0.12 m launch tag keeps its lesson size, so the origin tolerance stays ~2.5 cm.
    drift = .05 if spot != (0, 0) else .025
    for dx, dy in [(0, 0), (drift, 0), (0, drift), (-drift, -drift), (drift * .7, -drift * .7)]:
        assert whole_markers_visible(spot[0] + dx, spot[1] + dy, GROUND_CAMERA_HEIGHT), (spot, dx, dy)


def test_markers_unique_in_dictionary_and_not_overlapping():
    ids = [m["id"] for m in MAP]
    assert len(ids) == len(set(ids))
    assert all(0 <= i < 49 for i in ids)  # 49 is reserved as the "missing marker" test ID
    for a, b in itertools.combinations(MAP, 2):
        # White quiet zones (1.3 x size, as generated and printed) must not overlap.
        gap = (a["size"] + b["size"]) * 1.3 / 2
        assert abs(a["x"] - b["x"]) >= gap or abs(a["y"] - b["y"]) >= gap, (a["id"], b["id"])


def test_lesson_semantics_unchanged():
    by_id = {m["id"]: m for m in MAP}
    assert (by_id[0]["x"], by_id[0]["y"], by_id[0]["size"]) == (0, 0, .12)
    assert (by_id[1]["x"], by_id[1]["y"]) == (.6, .6)
    assert 49 not in by_id
