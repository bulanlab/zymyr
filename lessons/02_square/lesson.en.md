# Square Flight

Status: authored; flight acceptance has not been run.

## Goal

Fly all four sides and return to the starting point.

## Theory

The map frame is fixed: x east, y north, z up. Turning the aircraft does not rotate these axes.

## Task

Run a 0.6 m square. Change its side to 0.4 m, then reverse the route.

```bash
docker compose run --rm --build sim python3 -m examples.square
```

## Assessment

The checker observes the real trajectory, corner order, return, and landing.

```bash
docker compose run --rm sim python3 -m pytest lessons/02_square -v
```
