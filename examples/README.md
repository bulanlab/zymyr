# Examples / Мысалдар / Примеры

All commands run from the repository root. / Команды выполняются из корня проекта. / Командалар жоба түбірінен орындалады.

| Module | Қазақша | Русский | English |
| --- | --- | --- | --- |
| `takeoff_land` | Көтерілу және қону. Биіктікті өзгертіңіз. | Взлёт и посадка. Меняйте высоту. | Take off and land. Change the height. |
| `square` | Шаршы бойымен ұшу. Қабырға ұзындығын өзгертіңіз. | Квадрат. Меняйте длину стороны. | Fly a square. Change the side length. |
| `marker_route` | Маркерлер бойынша бағыт. Нүктелер ретін өзгертіңіз. | Маршрут по меткам. Меняйте порядок точек. | Visit mapped markers. Change the waypoint order. |
| `find_marker` | Маркерді іздеп қону. ID мәнін өзгертіңіз. | Найти метку и сесть. Меняйте ID. | Find a marker and land. Change the ID. |

```bash
docker compose run --rm --build sim python3 -m examples.takeoff_land
```

Replace the module name to select another example. Hardware flight remains gated pending acceptance; the SDK uses the same service interface. / Замените имя модуля для другого примера. Полёты на железе закрыты до приёмки; интерфейс SDK общий. / Басқа мысал үшін модуль атауын өзгертіңіз. Қабылдау сынағына дейін нақты ұшуға рұқсат жоқ; SDK интерфейсі ортақ.
