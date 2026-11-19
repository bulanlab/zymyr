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

## Assessment

Require a fresh observation of the correct ID, landing near the target, and a finite search deadline.

```bash
docker compose run --rm sim python3 -m pytest lessons/03_find_marker -v
```
