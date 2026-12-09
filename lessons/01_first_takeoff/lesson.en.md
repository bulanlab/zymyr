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

## In the web editor

Open `/editor`, choose the lesson and press “First takeoff”. “Python from blocks” shows the same mission as Python; edit it and press “Run Python”. The program runs on the server in an isolated process with time and memory limits; modules `zymyr`, `math`, `time`, `random` are available, importing from `examples` is not. The failing line number appears under the program, and the server lesson assessment after landing. “Abort and land” stops the program and requests landing.

## Assessment

The aircraft reaches the requested height, stays inside the geofence, and lands.

```bash
docker compose run --rm sim python3 -m pytest lessons/01_first_takeoff -v
```
