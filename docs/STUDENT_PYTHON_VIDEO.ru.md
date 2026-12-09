# Ученический Python и видео камеры (P09)

Статус на 10 декабря 2026: **реализовано и проверено на кинематическом test double; не проверено в PX4/Gazebo, на Raspberry Pi и с реальной камерой.** Этот документ не является полётной или аппаратной приёмкой. Он описывает, что именно работает, чем это проверено и что осталось проверить на целевом оборудовании.

English summary at the end.

## Что добавлено

| Часть | Файлы | Назначение |
| --- | --- | --- |
| Песочница Python | `sdk/python/zymyr/sandbox.py`, `sdk/python/zymyr/_sandbox_child.py` | Проверка программы до запуска, запуск в отдельном процессе с ограничениями, сбор вывода, отчёт об ошибке со строкой |
| API сервиса | `sdk/python/zymyr/server.py` | `program_start`, `program_status`, `program_stop`, учётные данные запуска, `video_status`, `GET /video/frame` |
| Видео | `sdk/python/zymyr/video.py`, `ros2/zymyr_bridge/zymyr_bridge/camera_feed.py` | Буфер последнего кадра, синтетический тестовый шаблон для TestBackend, отдельный камерный процесс с JPEG-кадрами из `/zymyr/down/image` и чтение их сервисом через файл в RAM |
| Редактор | `sdk/python/zymyr/static/editor.*` | Панель «Программа на Python» (из блоков или вручную), вывод, остановка, подсветка блока по строке ошибки; панель видео с оценкой задержки; тексты kk/ru/en |
| Изоляция ОС | `ProgramRunner(user=...)`, `zymyr-server --sandbox-user`, `image/sandbox/` | Отдельная учётная запись без доп. групп, `RLIMIT_NPROC`, правила nftables, запрет запуска от root |
| Уроки | `lessons/*/lesson.{kk,ru,en}.md` | Раздел о запуске урока в веб-редакторе через Python |
| Проверки | `tests/test_sandbox.py`, `tests/test_sandbox_os.py`, `tests/test_video.py`, `web/tests/editor.cjs` | Новые pytest-проверки и 4 новых браузерных сценария |

PX4, Gazebo, лимиты полёта, проверки супервизора, SITL-тесты и `backend.py` не изменялись.

## Как устроен запуск ученического Python

Программа ученика никогда не выполняется внутри процесса сервиса. Сервис запускает отдельный процесс `python -I` и управляет им только через тот же HTTP API, что и обычный SDK. Все лётные проверки (геозона, скорость, высота, свежесть телеметрии, батарея, lease, deadline, защёлка посадки) остаются на стороне супервизора и не зависят от песочницы.

Уровни защиты, от внешнего к внутреннему:

1. **Отдельный процесс.** Новая сессия процессов (`start_new_session`), пустой временный каталог, минимальное окружение, `-I` (без пользовательского site-packages и переменных `PYTHON*`). Учётные данные передаются через stdin, а не через аргументы командной строки.
2. **Лимиты ядра** (POSIX `setrlimit`, до запуска кода ученика): CPU 20 с, адресное пространство 768 МиБ, 64 открытых файла, запрет создания файлов (`RLIMIT_FSIZE=0`), без core dump. Фактически применённые значения возвращаются в `limits_applied`.
3. **Родительский контроль.** Общее время выполнения 300 с, вывод не более 64 КиБ (дальше отбрасывается с флагом `truncated`), принудительное `SIGKILL` всей группы процессов при остановке или таймауте.
4. **Статическая проверка (AST) до запуска.** Импорт только `zymyr`, `math`, `time`, `random`; запрещены имена с `__` (кроме чтения `__name__`), атрибуты с `_`, интроспекция кадров/генераторов/трассировок (`gi_frame`, `f_globals`, `tb_frame` и т. п.), `str.format`/`format_map` (вместо них f-строки); не больше 32 КиБ и 20 000 узлов. Ошибка возвращается с номером строки.
5. **Ограниченные builtins и audit hook (PEP 578) в дочернем процессе.** Удалены `open`, `eval`, `exec`, `compile`, `input`, `getattr`/`setattr`/`delattr`, `globals`/`locals`/`vars`, `dir`, `help`, `__import__` и др. Модуль `zymyr` для ученика — фасад только с `Drone`, `FlightError`, `Position`, `Marker`. Неотключаемый audit hook блокирует запуск процессов (`os.system`, `subprocess`, `fork`, `exec*`, `posix_spawn`), запись файлов и чтение вне каталогов Python, удаление/переименование файлов, листинг каталогов, `ctypes`, новые импорты, `exec`/`compile` после старта, UDP и любые сокеты кроме TCP к адресу и порту сервиса, DNS-запросы к другим хостам, `bind`. Это и есть запрет обхода управляющего сервиса: прямой DDS-трафик (UDP) к PX4 и посторонние сетевые соединения невозможны из Python-кода.
6. **Ограниченный ключ запуска.** Программа получает отдельный случайный ключ, а не ключ оператора. С ним доступны только `acquire`, `heartbeat`, `release`, `command`, `result`, `status`, `stop`, `marker`, `led`, `lesson_report`, `compile_mission`. Запрещены `reset`, `teacher_limits`, `attempt_report`, `program_*`, `video_status`, `GET /video/frame` (код `PROGRAM_FORBIDDEN`). Ключ перестаёт действовать сразу после завершения программы.

7. **Уровень ОС (включается при развёртывании).** С `--sandbox-user` (или `ZYMYR_SANDBOX_USER`) программа запускается от отдельной непривилегированной учётной записи без дополнительных групп и с `RLIMIT_NPROC=32`. Правила `image/sandbox/zymyr-sandbox.nft` разрешают этой учётной записи только TCP к порту сервиса на loopback, а UDP/multicast DDS, другие порты и хосты блокирует ядро, даже если обойти защиту внутри Python. При старте сервис проверяет, что учётная запись может запустить Python и прочитать SDK, и при ошибке не стартует. Под root без `--sandbox-user` запуск ученического Python отключается. Настройка — `image/sandbox/README.md`.

Одновременно выполняется не больше одной программы; запуск невозможен, пока аппаратом управляет другая сессия (`PROGRAM_BUSY`, `BUSY`).

### Завершение и посадка

Если программа завершилась нормально, `Drone.__exit__` сам сажает аппарат и освобождает сессию, как и раньше. Если программа упала, превысила лимит, была остановлена или убита, сервис сам вызывает `supervisor.stop("PROGRAM_<причина>")` (защёлка посадки) и снимает сессию. Lease супервизора (2 с) остаётся независимой защитой на случай, если и сервис не успел среагировать. Повторный запуск после посадки, как и раньше, требует явного `reset`.

Причины завершения в `program_status.reason`: `COMPLETED`, `EXCEPTION` (с `error.type`, `error.code` для `FlightError`, `error.line`), `CPU_LIMIT`, `WALL_TIMEOUT`, `MEMORY_LIMIT`, `STOPPED`, `KILLED`, `EXITED`. Если в запуске указан урок, после посадки ответ содержит `assessment` — ту же серверную оценку, что и `lesson_report`.

### Связь с Blockly и уроками

- Кнопка «Python из блоков» помещает в редактор ровно тот Python, который выдаёт `compile_mission`; он проходит проверку песочницы без изменений (это проверяется тестом).
- Если программа не менялась после генерации, строка ошибки подсвечивает соответствующий блок (используется существующая карта `python_line`).
- Стартовые файлы трёх уроков и самодостаточные примеры `examples/square.py`, `examples/takeoff_land.py` проходят проверку и выполняются в песочнице. `examples/find_marker.py` и эталонные решения уроков импортируют `examples.*` и предназначены для запуска из репозитория разработчиком; в песочнице такой импорт отклоняется. Офлайн-проверка: `python -m zymyr.sandbox check файл.py`.
- Отключение на сервере: `zymyr-server --no-student-python` (ответ `PROGRAM_DISABLED`).

## Видео

Видео — только средство наблюдения. Управление, локализация по ArUco и оценка урока не используют кадры видео; `vision_node` работает независимо. Хранится только последний кадр: в памяти сервиса или одним файлом в RAM-каталоге (`/dev/shm`). Видеозапись не ведётся.

- `GET /video/frame` с заголовком `Authorization: Bearer <ключ оператора>` возвращает последний кадр и заголовки `X-Zymyr-Frame-Seq`, `X-Zymyr-Frame-Age-Ms`, `X-Zymyr-Frame-Source`, `X-Zymyr-Capture-Age-Known`.
- Кадр старше 1 с не отдаётся (`503 VIDEO_STALE`), чтобы старое изображение не выглядело как текущее. Нет кадров — `503 VIDEO_UNAVAILABLE`. Браузер в обоих случаях скрывает изображение.
- `video_status` возвращает частоту кадров, возраст, размер, источник.
- Источник для PX4/Gazebo — **отдельный процесс** `zymyr_bridge.camera_feed` (`ros2 run zymyr_bridge camera` или `python3 -m zymyr_bridge.camera_feed --dir /dev/shm/zymyr-video`). Он подписывается на `/zymyr/down/image` (ту же тему, что у `vision_node`), отдаёт не больше 10 кадров/с, уменьшает до 640 px по ширине, кодирует JPEG качества 70 и атомарно заменяет один файл `latest.frame` в RAM-каталоге. Сервис читает этот файл только при `--video-dir` (или `ZYMYR_VIDEO_DIR`).
  - Кадры камеры (около 1 МБ) не декодируются в процессе супервизора и PX4-бэкенда, чтобы не отнимать у управления полётом интерпретатор Python (GIL). Это закреплено тестом.
  - Без `--video-dir` видео с PX4 выключено, и процесс управления работает как раньше. Точка входа SITL (`sim/container/entrypoint.sh`) не менялась: в контейнере камерный процесс и `--video-dir` нужно запустить вручную.
  - Возраст кадра = (часы ROS-узла − штамп кадра, измерено после кодирования) + время с записи файла (`CLOCK_MONOTONIC` общий для процессов Linux). Неправдоподобный возраст (отрицательный или больше 10 с) помечается как «время съёмки неизвестно», а не подменяется нулём. Файл с часами записи «из будущего» считается устаревшим.
  - Тестовый шаблон вместо камеры никогда не подставляется.
- Источник для `--backend test`: `TestCamera` рисует клетчатый пол и метки тестового двойника относительно его положения. В интерфейсе он подписан «ТЕСТОВЫЙ ШАБЛОН, не камера».
- Браузер опрашивает кадры примерно 10 раз в секунду и показывает «задержка ≈ X мс (кадр Y мс + запрос Z мс), N к/с». Это задержка от штампа кадра до получения браузером. Она не включает экспозицию сенсора, декодирование и отображение, то есть это не задержка «от объектива до экрана». При сворачивании вкладки видео останавливается.
- `--no-video` отключает видео.

## Чем проверено

Python 3.12.3 и 3.13 на Linux x86_64 (облачная среда разработки, root, nftables), Google Chrome for Testing 158 через Playwright 1.62.1, а также GitHub Actions (Ubuntu 24.04, Python 3.12, не root).

- `pytest -m "not sitl"`, Python 3.12, root, `ZYMYR_SANDBOX_OS_TESTS=1`: **190 passed, 5 skipped**. Пропущены четыре SITL-модуля и проверка запуска сервиса не от root.
- `pytest -m "not sitl"`, Python 3.13, root, без переменной: **188 passed, 7 skipped**. Дополнительно пропущены два теста брандмауэра.
- До изменений: 140 passed, 4 skipped.
- `tests/test_sandbox.py` (27):
  - статические отказы;
  - audit hook в отдельном процессе: system, Popen, fork, запись, чтение `/etc`, UDP, AF_UNIX, чужой порт, DNS, exec/compile, новый импорт, listdir, remove, bind заблокированы; чтение stdlib и подключение к порту сервиса разрешены;
  - примеры и Python из Blockly проходят через песочницу с оценкой урока;
  - самостоятельная программа урока 3 по описанию из текста урока;
  - строка ошибки и код `GEOFENCE`; удалённые builtins;
  - ограниченный и отзываемый ключ запуска;
  - остановка летящей программы с посадкой;
  - лимиты CPU, общего времени, памяти (только Linux) и вывода; `RLIMIT_FSIZE=0`;
  - во всех девяти текстах уроков есть раздел о редакторе.
- `tests/test_sandbox_os.py` (7):
  - отказ для root и неизвестной учётной записи;
  - отказ без прав на смену пользователя (проверено под `nobody` через `setpriv`);
  - программа летит под `nobody` без доп. групп с `RLIMIT_NPROC=32`;
  - сервис под root без `--sandbox-user` отключает Python;
  - правила nftables для учётной записи пропускают порт сервиса и блокируют другой TCP-порт, UDP 7400 и multicast DDS, не влияя на другие учётные записи;
  - полёт программы под `nobody` с включёнными правилами и оценкой урока.
- `tests/test_video.py` (17):
  - буфер кадров и возраст; отказ от некорректных кадров и часов;
  - передача кадра между процессами через файл: возраст, частота, устаревание, повреждённые файлы, часы «из будущего», только типы изображений;
  - формат BMP; тестовый шаблон и его декодирование OpenCV;
  - HTTP-авторизация, заголовки, `VIDEO_STALE`/`VIDEO_UNAVAILABLE`, CSP `img-src 'self' blob:`; кадр из файлового источника по HTTP;
  - кодировщик и запись кадров камерного процесса на поддельных ROS-сообщениях: rgb8 с уменьшением, mono8 с выравниванием строк, ограничение частоты, отказ на неподдерживаемых и обрезанных данных;
  - в процессе сервиса нет кода камеры и rclpy.
- `web/tests/editor.cjs`: прежние сценарии плюс четыре новых:
  - Python из блоков → запуск → серверная оценка урока 1;
  - отказ проверки до запуска;
  - остановка летящей программы и подтверждённая посадка;
  - видео тестового шаблона обновляется и скрывается.

  Локально 6 из 6 прогонов подряд под обычным сервисом и 7 из 7 с `--sandbox-user nobody`. На GitHub Actions workflow «Blockly editor» прошёл.
- GitHub Actions на `8d84cfe`, `46f7ad6`, `7352325`: «ZYMYR verification / unit», «Blockly editor» и «Raspberry Pi bench payload» прошли на каждом коммите.
- Задание SITL относится к работе Codex.
  - На `7352325` оно упало через 27 минут на этапе SITL-тестов, как и на `main` (`6c0176f`, 31 минута) и в ветке Codex: размер `sitl-evidence` одинаковый, около 1,4 МБ.
  - На `8d84cfe` камерный узел работал внутри процесса сервиса, и задание было снято по 60-минутному таймауту. После выноса камеры в отдельный процесс таймаута нет.
  - Подробный артефакт SITL из среды разработки скачать нельзя: хранилище артефактов недоступно.

Все полёты в этих проверках — кинематический test double, не PX4/Gazebo.

## Что ещё нужно проверить на реальном оборудовании и в SITL

1. **PX4/Gazebo SITL:** запуск трёх уроков через «Запустить Python» против настоящего PX4 после исправлений SITL в отдельной ветке Codex; остановка программы в полёте, падение программы, превышение лимитов — с независимыми данными положения Gazebo.
2. **Видео в Gazebo:** запустить `ros2 run zymyr_bridge camera` в контейнере и сервис с `--video-dir /dev/shm/zymyr-video`. Проверить, что `/zymyr/down/image` действительно публикуется, кодировки (`rgb8`/`bgr8`), фактическую частоту, нагрузку CPU отдельного процесса рядом с `vision_node`, согласованность часов ROS/Gazebo (`use_sim_time`). Иначе возраст будет «неизвестен». ROS-часть `CameraFeed` здесь не запускалась, потому что ROS 2 в среде нет; проверены кодировщик, запись и чтение файла.
3. **Измерение задержки видео «от объектива до экрана»:** снять камерой экран с миллисекундным таймером и сравнить с тем же таймером в браузере, не менее 100 кадров, отдельно по Wi-Fi стенда. Показатель в интерфейсе — только часть этой задержки.
4. **Raspberry Pi:** время запуска процесса Python (ожидаемо 0,2–1 с), достаточность 768 МиБ адресного пространства на 64-битной Pi OS, работа `RLIMIT_*` в целевом образе, влияние программы ученика на цикл супервизора и `vision_node` под нагрузкой (P11/P12). При необходимости — понизить лимиты.
5. **Изоляция ОС на Pi.** Отдельная учётная запись и правила nftables реализованы и проверены в Linux-контейнере (root). На Pi OS не проверены, установщик стенда их не настраивает. Файловая система ограничена только правами Unix и audit hook: mount namespace, read-only корня и seccomp нет. Без `--sandbox-user` (обычный запуск разработчиком не от root) действует только защита внутри Python. Для класса нужен `--sandbox-user` плюс nftables, затем выполнить `sudo ZYMYR_SANDBOX_OS_TESTS=1 python -m pytest tests/test_sandbox_os.py` на самом Pi.
6. **macOS:** `RLIMIT_AS` там не применяется (`limits_applied` покажет `null`); тест памяти пропускается. Целевая платформа — Linux.
7. **Педагогическая и языковая проверка** новых текстов kk/ru/en, особенно казахских, носителем языка.

## English summary

Student Python programs now run server-side in a separate `python -I` process with kernel resource limits (CPU, memory, files, no file creation), a wall-clock deadline, a bounded output buffer, a static AST policy, restricted builtins and an audit hook that blocks process creation, file writes, non-service sockets/UDP (so no direct DDS access) and dynamic code. The child holds a run-scoped API credential that cannot reset, change teacher limits, read video or start programs, and is revoked when the run ends; on failure, stop or timeout the service latches landing. The editor gains a Python panel (from blocks or typed), output, stop, error-line → block highlighting, and a camera view with an approximate latency readout; stale frames are refused rather than shown. Verified only against the kinematic test double (176 passed, 4 skipped on Python 3.12/3.13; browser checks in Chrome). An OS layer is available: `--sandbox-user` runs programs under a dedicated account with no supplementary groups and RLIMIT_NPROC, `image/sandbox/zymyr-sandbox.nft` confines that account to the service port in the kernel (UDP/DDS blocked), and student code is never run as root. Not verified: PX4/Gazebo, the Gazebo camera topic, glass-to-glass latency, and Raspberry Pi performance and OS setup (the OS layer was tested in a Linux container as root, not on Pi OS).
