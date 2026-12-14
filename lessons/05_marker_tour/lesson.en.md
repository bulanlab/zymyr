# Marker tour: conditions and the camera

Level: Python (grades 9–11).

## Goal

Fly to markers 1 and 2, confirm each with the camera, come back to the centre and land.

## Theory

`drone.wait_for_marker(id, timeout)` waits until the camera sees the marker and returns its map coordinates. If the marker is not found in time it returns `None`. The program must check this — `if marker is None:` — and decide what to do next. That is how a robot reacts to what it sees instead of flying blind.

## Task

1. In Python mode pick lesson "5 · Marker tour" and press "Starter code".
2. Write the condition: if the marker is missing, red light and `break`; otherwise fly to `marker.x, marker.y` and turn the light green.
3. Run it. Then change marker 2 to 49 (not in the cage) and see how the program reacts.

## Check

The server checks that the camera saw marker 1 while the drone was above (0.6, 0.6), then marker 2 above (−0.6, 0.6), and that the drone then landed within 0.12 m of the start.
