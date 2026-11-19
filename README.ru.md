# BULAN ZYMYR

[Қазақша](README.kk.md) · [Русский](README.ru.md) · [English](README.en.md)

Открытый учебный набор автономного дрона BULAN Lab, Астана. Единый курс для старших классов, колледжей и вузов.

**Статус — исходный код предварительной версии. Локальные тесты пройдены; PX4/Gazebo ещё не запускались в текущем окружении. Реальные полёты заблокированы до аппаратной приёмки.**

## Первый полёт в симуляторе

Нужен компьютер разработчика с Linux amd64, Docker Engine и Compose v2. Начальный ориентир — 4 ядра, 16 GB RAM и 40 GB свободного места; требования нужно подтвердить измерением. На компьютере заказчика запуск не требуется.

```bash
docker compose run --rm --build sim
```

Первый запуск собирает PX4 и ROS 2 из исходников и может занять существенно больше 15 минут. Цель «первый полёт за 15 минут» достижима только после выпуска проверенного готового образа; пока она не подтверждена.

```bash
docker compose run --rm sim python3 -m examples.square
docker compose run --rm sim python3 -m examples.marker_route
docker compose run --rm sim python3 -m examples.find_marker
```

## Проверка

```bash
docker compose run --rm sim python3 -m pytest -m sitl -v --junitxml=/opt/zymyr/logs/sitl.xml
```

Эта команда должна выполнить реальные задания PX4 SITL/Gazebo. Успех модульных тестов не заменяет этот результат. Журналы появляются в artifacts/sim.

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

## Ограничения

Веб-редактор, Blockly, пароль преподавателя и образ Raspberry Pi пока не реализованы. HTML в design — макет. SDK photo пока не входит в реализацию. Тестовый backend — кинематическая модель для тестов, а не симулятор полёта.

## Лицензии

Оригинальный код — Apache-2.0. Учебные материалы и пользовательские тексты — CC BY 4.0. Сторонние проекты сохраняют свои лицензии.

[Architecture](ARCHITECTURE.md) · [SDK contract](SDK_SPEC.md) · [Developer handoff](HANDOFF.md) · [Course](COURSE.md) · [Hardware](HARDWARE.md)
