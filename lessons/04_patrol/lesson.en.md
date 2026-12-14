# Patrol: loops

Level: Python (grades 9–11).

## Goal

Fly the square twice in a row and land at the start without repeating commands by hand.

## Theory

A `for` loop repeats the same actions. `for lap in range(2)` runs its body twice, and `for x, y in CORNERS` walks through the list of corners. The program gets shorter and harder to get wrong: the coordinates live in one place.

## Task

1. Open the editor, switch to Python and pick lesson "4 · Patrol". Press "Starter code".
2. Inside the laps loop add a second loop over `CORNERS` with `drone.navigate(x, y, 0.8, speed=0.3)`.
3. Run the program and watch the map: the drone visits the corners twice.
4. Extra: print `drone.get_telemetry().battery` after every lap.

## Check

The server checks the flight log: takeoff to 0.8 m, eight corners in order (0.6, 0) → (0.6, −0.6) → (0, −0.6) → (0, 0), twice, then landing. Each corner within 0.12 m.
