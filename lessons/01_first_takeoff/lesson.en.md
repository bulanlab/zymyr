# First Takeoff

Status: authored; flight acceptance has not been run.

## Goal

Check readiness, take off to 0.8 m, and land.

## Theory

Height is measured in metres from the map origin. Commands wait for measured arrival. Landing does not immediately cut motor power.

## Task

Run the example in SITL. Change the height to 1.0 m. Try 1.6 m and explain why the command is rejected.

```bash
docker compose run --rm --build sim python3 -m examples.takeoff_land
```

## Assessment

The aircraft reaches the requested height, stays inside the geofence, and lands.

```bash
docker compose run --rm sim python3 -m pytest lessons/01_first_takeoff -v
```
