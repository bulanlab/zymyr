# BULAN ZYMYR

[Қазақша](README.kk.md) · [Русский](README.ru.md) · [English](README.en.md)

An open educational autonomous drone kit by BULAN Lab, Astana. One course for upper secondary schools, colleges and universities.

**Status: prerelease source code. Local tests passed; PX4/Gazebo have not been executed in the current environment. Hardware flight is gated pending acceptance.**

## First flight in simulation

A developer needs Linux amd64, Docker Engine and Compose v2. Initial planning allowance: 4 cores, 16 GB RAM, 40 GB free disk; measure actual requirements during acceptance. No execution is required on the customer laptop.

```bash
docker compose run --rm --build sim
```

The first run builds PX4 and ROS 2 from source and may take substantially longer than 15 minutes. The 15-minute first-flight objective requires a tested prebuilt image and has not yet been demonstrated.

```bash
docker compose run --rm sim python3 -m examples.square
docker compose run --rm sim python3 -m examples.marker_route
docker compose run --rm sim python3 -m examples.find_marker
```

## Verification

```bash
docker compose run --rm sim python3 -m pytest -m sitl -v --junitxml=/opt/zymyr/logs/sitl.xml
```

This command must execute real PX4 SITL/Gazebo missions. Passing unit tests does not replace it. Logs are written to artifacts/sim.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e './sdk/python[test,vision]'
python -m pytest -m 'not sitl' -v
```

## SDK

```python
from zymyr import Drone

with Drone() as drone:
    drone.takeoff(0.8)
    drone.navigate(0.6, 0.0, 0.8, speed=0.3)
    drone.land()
```

## Limitations

The web editor, Blockly, teacher password system and Raspberry Pi image are not implemented. HTML under design is a mockup. SDK photo is not implemented yet. The test backend is a kinematic test double, not a flight simulator.

## Licensing

Original code: Apache-2.0. Learning materials and user-facing text: CC BY 4.0. Third-party projects retain their own licences.

[Architecture](ARCHITECTURE.md) · [SDK contract](SDK_SPEC.md) · [Developer handoff](HANDOFF.md) · [Course](COURSE.md) · [Hardware](HARDWARE.md)
