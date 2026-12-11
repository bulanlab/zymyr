# Find the Marker

Status: authored; flight acceptance has not been run.

## Goal

Find ArUco ID 1 and land on its mapped pad.

## Theory

The map stores marker coordinates. An observation confirms that the camera sees the marker now. A map entry alone is not a detection.

## Task

Run the search. Change target_id to 2. Select absent ID 49 and verify that the bounded search ends with a landing.

```bash
docker compose run --rm --build sim python3 -m examples.find_marker
```

## In the web editor

Open `/editor`, choose the lesson and press “Find marker”. “Python from blocks” shows the same mission as Python; edit it and press “Run Python”. The program runs on the server in an isolated process with time and memory limits; modules `zymyr`, `math`, `time`, `random` are available, importing from `examples` is not. The failing line number appears under the program, and the server lesson assessment after landing. “Abort and land” stops the program and requests landing. To search, call `drone.find_marker(1)` inside `try`/`except FlightError` and check `exc.code == "MARKER_NOT_FOUND"`.

## Assessment

Require a fresh observation of the correct ID, landing near the target, and a finite search deadline.

```bash
docker compose run --rm sim python3 -m pytest lessons/03_find_marker -v
```
