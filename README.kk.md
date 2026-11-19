# BULAN ZYMYR

[Қазақша](README.kk.md) · [Русский](README.ru.md) · [English](README.en.md)

BULAN Lab, Астана жасаған ашық автономды дрон оқу жиынтығы. Жоғары сыныптар, колледждер және университеттер үшін бірыңғай курс.

**Күйі — алдын ала нұсқаның бастапқы коды. Жергілікті тесттер өтті; ағымдағы ортада PX4/Gazebo іске қосылған жоқ. Аппараттық қабылдауға дейін нақты ұшуға рұқсат жоқ.**

## Симулятордағы алғашқы ұшу

Әзірлеушіге Linux amd64, Docker Engine және Compose v2 қажет. Бастапқы бағдар — 4 ядро, 16 GB RAM және 40 GB бос орын; талаптар өлшеумен расталуы тиіс. Тапсырыс берушінің компьютерінде іске қосу қажет емес.

```bash
docker compose run --rm --build sim
```

Алғашқы іске қосу PX4 пен ROS 2 кодын жинайды және 15 минуттан едәуір ұзақ болуы мүмкін. «15 минутта алғашқы ұшу» мақсаты тек тексерілген дайын образ шыққаннан кейін орындалуы мүмкін; әзірге расталған жоқ.

```bash
docker compose run --rm sim python3 -m examples.square
docker compose run --rm sim python3 -m examples.marker_route
docker compose run --rm sim python3 -m examples.find_marker
```

## Тексеру

```bash
docker compose run --rm sim python3 -m pytest -m sitl -v --junitxml=/opt/zymyr/logs/sitl.xml
```

Бұл команда нақты PX4 SITL/Gazebo тапсырмаларын орындауы тиіс. Модульдік тесттердің сәттілігі бұл нәтижені алмастырмайды. Журналдар artifacts/sim ішінде сақталады.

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

## Шектеулер

Веб-редактор, Blockly, оқытушы құпиясөзі және Raspberry Pi образы әлі іске асырылмаған. design ішіндегі HTML — макет. SDK photo әзірге іске асырылмаған. Тест backend — ұшу симуляторы емес, тесттерге арналған кинематикалық модель.

## Лицензиялар

Түпнұсқа код — Apache-2.0. Оқу материалдары және пайдаланушы мәтіндері — CC BY 4.0. Үшінші тарап жобалары өз лицензияларын сақтайды.

[Architecture](ARCHITECTURE.md) · [SDK contract](SDK_SPEC.md) · [Developer handoff](HANDOFF.md) · [Course](COURSE.md) · [Hardware](HARDWARE.md)
