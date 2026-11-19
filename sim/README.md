# Simulator / Симулятор / Симулятор

RU: Один контейнер содержит PX4 SITL, Gazebo Harmonic, ROS 2 Jazzy, DDS Agent, мост камеры, локализацию ArUco и сервис SDK. Он использует upstream x500_flow как инженерный стенд; динамика реального ZYMYR ещё не идентифицирована. Сетка клетки заменена твёрдыми стенами для проверки контактов; это не модель поведения сетки.

KK: Бір контейнерде PX4 SITL, Gazebo Harmonic, ROS 2 Jazzy, DDS Agent, камера көпірі, ArUco локализациясы және SDK сервисі бар. upstream x500_flow инженерлік стенд ретінде пайдаланылады; нақты ZYMYR динамикасы әлі анықталмаған. Тор қатты қабырғалармен көрсетілген; тордың мінез-құлқы модельденбейді.

EN: One container hosts PX4 SITL, Gazebo Harmonic, ROS 2 Jazzy, DDS Agent, camera bridge, ArUco localisation and the SDK supervisor. Upstream x500_flow is an engineering test platform; real ZYMYR dynamics are not identified yet. Solid cage boundaries approximate contact, not net dynamics.

```bash
docker compose run --rm --build sim
docker compose run --rm sim python3 -m pytest -m sitl -v
```

RU: Запуск headless, видео и GUI на хост не передаются. Цветной индикатор создаётся в мире, но его визуальная приёмка пока не выполнена. Журналы — artifacts/sim. Ожидаемый отказ сборки/тестов нельзя заменять запуском тестового backend.

KK: Іске қосу headless режимінде; хостқа видео немесе GUI берілмейді. Түрлі түсті индикатор әлемде жасалады, бірақ оның визуалды қабылдауы орындалмаған. Журналдар — artifacts/sim. Жинау/тест қатесін тест backend арқылы жасыруға болмайды.

EN: Execution is headless; no host GUI/video is exposed. A coloured indicator is created in the world, but visual acceptance remains pending. Logs: artifacts/sim. Never replace failed SITL acceptance with the test backend.
