> Актуальный аудит 20 ноября 2026: основная копия /Users/aimedet/Documents/GitHub/zymyr. 137 локальных тестов прошли на Python 3.12.14/macOS arm64, 4 SITL-модуля пропущены. Установка SDK проверена. Linux, Docker, Actions и аппаратная приёмка остаются неподтверждёнными. Ниже сохранена история прежних прогонов; она не заменяет текущие свидетельства.

# Проверка комплекта v0.1.0a1

Обновлено: 18 ноября 2026 года. Среда: macOS arm64, Python 3.9.6, pytest 8.4.2, NumPy 2.0.2, OpenCV 4.14.0, MkDocs 1.6.1 / Material 9.7.7. Целевой Python 3.12 проверяется отдельным заданием CI, которое здесь не запускалось.

## Выполнено

- `pytest -m 'not sitl' -v` — **117 passed, 4 skipped**, 86.91 s. XML сохранён в `artifacts/local-tests.xml`.
- Геозона, поворот body-frame, численные ограничения, низкая батарея и устаревшая позиция, тайм-аут, lease, остановка, ручной перехват, выход из границ и завершение сессии проверены на уровне логики.
- Локальный HTTP SDK проверен с настоящим loopback-сокетом; takeoff/land выполнялись на явно обозначенном кинематическом test double.
- Все четыре примера завершились посадкой на test double.
- ArUco проверен на искусственном изображении; неизвестный ID и пустое изображение не считаются наблюдением карты. Положение проверено через проекцию известных 3D-точек.
- Генерация мира и камеры проверена на синтетическом SDF-входе; повторный запуск не дублирует камеру.
- `mkdocs build --strict` — успешно. Проверяет сборку и ссылки, а не качество перевода или визуальную приёмку.
- Python AST/компиляция, YAML/JSON, XML девяти печатных SVG и синтаксис entrypoint shell проверены.

- Добавлены проверки отдельного пароля преподавателя, ограничения частоты попыток, атомарности изменений, запрета смены параметров при занятом управлении и верхних границ профиля. HTTP проверяет отдачу панели без встроенных секретов и работу режима преподавателя.

## Не выполнено

Проверка веб-среды с PX4/Gazebo, произвольный ученический Python и его изоляция, видео, сборка загрузочного образа Raspberry Pi; Docker build, реальный PX4 SITL/Gazebo, ROS 2 runtime, рендер камеры Gazebo, слияние optical flow/ArUco, световой маркер Gazebo, испытания отказов в SITL, аппаратный стенд и полёты. Четыре пропуска pytest — модуль SITL и три модуля уроков, а не четыре успешных полёта.

Состояние проекта — исходники для интеграционной приёмки. В соответствии с требованием заказчика этап 1 не помечен готовым, пока не пройдут реальные испытания симулятора.

## Дополнение по кабельной ведомости

12 тестов `tests/test_harness.py` прошли отдельно; отчёт `artifacts/harness-tests.xml`. Проверены неполные записи, повторы идентификаторов и недопустимые длины. Проверка `hardware/harness.json --release` ожидаемо возвращает код 1: производственные данные и подтверждения стенда отсутствуют. Это проверка заполнения, не электрическая сертификация. Эти проверки также включены в актуальный общий прогон 76 тестов выше.

## Дополнение по стендовому пакету Raspberry Pi

10 тестов `tests/test_pi_bench.py` прошли отдельно; XML — `artifacts/pi-bench-tests.xml`. Проверены повторяемость архива в одной среде, хеши, отказ при повреждении/подмене файлов symlink, фильтрация хоста, отсутствие секретов в отчёте и атомарная запись. Установка root и systemd на реальном Pi не запускались. CI для Linux подготовлен, здесь не выполнялся. Этот пакет не является загрузочным образом или разрешением полётов.

## Редактор Blockly

Добавлены компилятор разрешённых миссий, локальные ресурсы Blockly 12.3.1, экспорт Python и браузерный исполнитель команд SDK. 18 тестов компилятора и 2 HTTP-проверки входят в итоговые 76 локальных тестов. Полный прогон также включает ранее отдельные тесты кабелей и Pi. Браузерный отчёт — artifacts/web/result.json; используется исключительно test double. Снимок редактора — artifacts/web/editor.png. Подробности и ограничения — web/README.md.


## Ядро обратной связи, 14 ноября 2026

25 тестов `tests/test_feedback.py` прошли отдельно; `artifacts/feedback-tests.xml`. Проверены три урока на трёх языках, порядок точек, отсутствие метки, неправильное место посадки, неполные/некорректные данные и отсутствие изменения входного журнала. Это синтетические данные, не испытания PX4/Gazebo. Основной прогон 76 тестов выше относится к предыдущей версии; новые 25 проверок записаны отдельно.


## Панель помощника, 14 ноября 2026

Общий прогон обновлён: 101 passed, 4 skipped. Предыдущие дополнения описывают историю отдельных проверок. Браузерный прогон включает подсказки на трёх языках, HEIGHT, завершение миссии без объявления оценки урока и потерю связи с результатом unknown; `artifacts/web/result.json`, актуальный снимок `artifacts/web/editor.png`. Проверено на кинематической модели, не PX4/Gazebo.


## Автоматическая оценка с серверной записью

Итоговый общий прогон: 110 passed, 4 skipped, 46.57 s. Добавлены проверки ограниченной записи, нового сеанса, пропусков/устаревания данных, возраста маркера, доступа владельца, игнорирования клиентского evidence, отказа после остановки и успешного прохождения всех трёх примеров через HTTP SDK. Источник данных — кинематический TestBackend, не PX4/Gazebo. Браузер проверяет автоматический отчёт первого урока и сброс отображаемой оценки при смене урока. Постоянное хранение журналов и независимая физическая приёмка не выполнены.


## Маркерный блок и экспорт попытки

Общий прогон: 112 passed, 4 skipped, 46.81 s. Добавлены проверки компиляции find_marker и отклонения некорректных ID; экспорт отделён от внутренней записи, не содержит управляющую сессию и сериализует неконечные измерения как null. HTTP проверяет отчёт после остановки. Браузерный прогон подтвердил третий урок через маркерный блок, скачивание прерванной попытки и отсутствие ключа доступа в файле. Все результаты получены на TestBackend; это не подтверждение обнаружения меток реальной камерой или SITL.


## Привязка ошибок к блокам

Итоговый последовательный прогон: 113 passed, 4 skipped, 46.92 s. Проверены индексы команд в ошибках компилятора. Браузер подтвердил подсветку неверной высоты, сброс после изменения и наличие снимка программы с номерами строк в отчёте прерванной попытки.

Первый общий прогон одновременно с браузером дал 4 отказа по свежести данных (два HTTP-урока и две проверки преподавателя); повторный прогон отдельно от браузера прошёл полностью. Это указывает на чувствительность тестов с реальными часами к нагрузке, но не доказывает единственную причину. Пороги безопасности не ослаблены. Для CI следует запускать браузер и эти тесты раздельно; требуется дальнейшая проверка задержек в целевой среде.


## Устойчивость записи и тестов, 18 ноября 2026

Общий прогон в восстановленной среде: 117 passed, 4 skipped, 86.91 s. Python 3.9.6, pytest 8.4.2, NumPy 2.0.2, пакет opencv-contrib-python-headless 4.14.0.94. Тесты преподавателя используют управляемые часы и отдельно проверяют отказ при устаревшей телеметрии. В рабочем коде пороги не менялись. Добавлены случаи неверного отсчёта между сохранениями, обратного хода времени, диагностических кодов и переполнения маркерного журнала. Браузер на этом шаге не перезапускался: его предыдущий отчёт относится к версии с подсветкой блоков. HTTP-интеграция, включая все три урока, проверена текущим прогоном. PX4/Gazebo и целевой Python 3.12 здесь не запускались.


## Пакет приёмки разработчиками, 18 ноября 2026

Добавлен tools/run_acceptance.py: целевая среда Linux amd64, отдельный каталог доказательств, журналы Docker/Compose/build/SITL, отпечатки исходников и строгая проверка ожидаемых 10 случаев JUnit. 7 тестов сборщика прошли отдельно; artifacts/acceptance-tool-tests.xml. Проверены пропущенные, ошибочные, отсутствующие и повреждённые отчёты, а также сохранение вывода неудачной команды. Это тесты инструмента приёмки, не запуск Docker/SITL. Предыдущий полный прогон 117 тестов не повторялся: исполняемый код дрона на этом шаге не менялся.


## Аудит чистой GitHub-копии, 20 ноября 2026

- База cfcafa6, исходное дерево чистое. Изменения основной копии не переносятся автоматически обратно в прежнюю папку Aimedet.
- Python 3.12.14, pytest 8.4.2, numpy 2.0.2, opencv-contrib-python-headless 4.14.0.94. Общий прогон: 127 passed, 4 skipped, 86.16 s; artifacts/local-tests.xml.
- После последнего изменения фильтра упаковки отдельно: 3 passed, 0.04 s; artifacts/packaging-tests.xml. Ранее совместная проверка упаковщика и verifier: 10 passed; artifacts/acceptance-tool-tests.xml.
- pip install --no-deps ./sdk/python успешно создал и установил zymyr 0.1.0a1. Импорт из site-packages и наличие editor.html/editor.js/coach.js/Blockly/media проверены из /tmp без PYTHONPATH.
- Реальная упаковка с отсутствующими отчётами прошла; PACKAGE_STATUS.json явно перечисляет недостающие свидетельства. Отсутствие исходников остаётся ошибкой. Кеши, build и egg-info не включаются.
- Workflow SITL переведён на run_acceptance.py и обязательные 10 случаев; pytest запускается без TTY. Unit XML сохраняется как артефакт. Эти изменения workflow локально просмотрены, но на Actions не исполнялись.
- Docker/ROS/Gazebo не установлены. GitHub API в сеансе отсутствует; HTTPS Git не авторизован. Нельзя делать вывод об удалённом статусе Actions.

## Проверка независимых свидетельств SITL, 20 ноября 2026

15 локальных тестов валидатора журналов и инструмента приёмки прошли на Python 3.12.14; `artifacts/sitl-validator-tests.xml`. Проверены старые данные GNSS, прекращение потока, разрывы позиции, отсутствие посадки, неподвижная модель, некорректные числа, повторные метки времени и выход за границы. Это синтетические проверки валидатора, не выполненные полёты PX4/Gazebo. Журналы отдельных миссий теперь имеют уникальные папки и сохраняются при ошибках.

## Дополнение к сценариям SITL, 20 ноября 2026

Добавлены подготовительный возврат к началу карты через обычный SDK (без телепортации) и обязательная проверка серверного отчёта для трёх уроков. Отчёт сохраняется до завершения сессии. Код проверен синтаксически; поведение этих сценариев требует настоящего SITL. Экспорт ULog и состава сборки проверен двумя локальными тестами с искусственными файлами; настоящий ULog ещё не получен.

## Полный текущий локальный прогон, 20 ноября 2026

`pytest -m "not sitl"` на Python 3.12.14: **137 passed, 4 skipped**, 44,69 с. Отчёт: `artifacts/local-tests.xml`. Четыре пропуска относятся к модулям настоящего SITL. После этого изменялись только исключения Docker-контекста, состав отпечатка исходников и инструкции; инструмент приёмки дополнительно проверен отдельно. Docker/Actions, аппаратные испытания и учебный пилот не выполнены.

## First Linux CI evidence, 20 November 2026

Run 44686313057, source 84b3ebe, archive sitl-evidence.zip: Docker build completed and exported image sha256:2886eab2e78dcfcb362b4c07cc36bdc28116930f62263c34d2e814990def1606. Runtime failed before pytest: Gazebo CLI listed transport commands but no sim command. The package manifest includes gz-harmonic and gz-sim8-cli 8.15.0; ROS gz-tools/transport vendor packages are also installed. No SITL JUnit or flight success exists.

Fix candidate: add /usr/share/gz to GZ_CONFIG_PATH after ROS setup, preserving existing paths. Add a Harmonic CLI version gate in build and startup. Mixed installation command discovery is documented at https://github.com/gazebosim/gz-launch#known-issue-of-command-line-tools. The environment fix and shell syntax are checked locally; successful runtime requires the next Linux CI run.

## Второй журнал Linux CI, 20 ноября 2026

Архив sitl-evidence (1).zip, прогон 20261120T070319Z-919317b6: исправление CLI подтверждено (8.15.0), ROS-мосты созданы. PX4 завершил запуск по тайм-ауту ожидания scene/info; gazebo.log пуст. Полётные тесты не начались. Конкретная причина недоступности сервиса из этого журнала не установлена.

Исправлен отдельный найденный дефект генератора: явный список плагинов мира теперь переносится из server.config закреплённой версии PX4-gazebo-models, включая IMU и OpticalFlowSystem, вместо четырёх вручную перечисленных систем. Добавлены подробный вывод Gazebo и проверка scene/info перед запуском PX4. Это кандидат для следующего CI, не подтверждение успешного полёта.

## Третий журнал Linux CI, 20 ноября 2026

Прогон 20261120T074047Z-5e187cd2 (b11ad79): мир zymyr_cage и scene/info успешно созданы, IMU и OpticalFlowSystem загружены. world-discovery.log выявил точную причину недоступности проверки: системный gz-transport-service 13.7.0 завершался с undefined symbol Node::ResolveServiceTypes из-за смешения системных и ROS vendor библиотек. PX4 ещё не запускался, полётов нет.

Исправление: gz и PX4 запускаются дочерними процессами без ROS LD_LIBRARY_PATH; gz использует только системный каталог конфигурации. ROS-процессы сохраняют своё окружение. Сборка и старт теперь проверяют загрузку символов транспортной утилиты через LD_BIND_NOW. Три локальных теста проверяют изоляцию окружения, сохранение настроек симуляции и передачу кода ошибки. Реальная проверка библиотек и полётов ожидает Linux CI.

## PX4 startup and initial attitude alignment, 20 November 2026

Run 44701480605 on 6c0176f: the first attempt was interrupted by runner shutdown (143). The second attempt built and started Gazebo/PX4 and produced a real ULog, but readiness timed out before flight tests. Evidence archive SHA256: 0037f957ab2e7f8fa19ac212847eb16e280145c2c1b76ce46d495c70a07814d3. Initial tilt/yaw alignment and optical flow appear in the ULog; heading_good_for_control was true for only about 0.06 s and then false on the ground.

Pinned PX4 EKF2.cpp assigns heading_good_for_control from isYawFinalAlignComplete(); EKF/ekf.h requires in-flight magnetometer alignment when using magnetic heading. It is therefore the wrong pre-takeoff gate. The bridge now requires fresh EstimatorStatusFlags with initial tilt/yaw alignment, valid finite local position/heading, and no detected estimator reset. Existing freshness, flight limits and PX4 arming checks remain enforced. Per-channel readiness diagnostics expose missing publishers, stale reception and executor health.

Local Python 3.12: 145 passed, 4 skipped before the attitude fix; 27 targeted readiness/safety tests passed after the fix. Linux flight acceptance remains pending. No successful flight or completed product is claimed.


## Review of Linux run 44749866871, 28 November 2026

Run 09022cb built Docker and printed SITL ready: all five required channels had publishers and fresh data, valid position, initial attitude alignment, and battery 0.9998. This proves startup readiness, not successful flight.

Pytest failed during collection: ordinary tests imported image and a source-tree ROS path absent from the runtime image. Marker filtering occurs after imports. Acceptance now explicitly collects sim/checks and lessons (all ten mandatory cases); the JUnit gate continues rejecting missing/skipped/failed cases. A regression test verifies the scoped command and ten-case report. Linux rerun remains required.


## Independent pose transport and rendering workload, 3 December 2026

Run 46937699182 (316095e) built successfully, then failed the first flight case before takeoff. PX4 local position remained valid, while low-rate battery/land/estimator channels exceeded the one-second wall-clock freshness gate. This coincided with simulation time advancing much more slowly than wall time. No safety threshold was relaxed.

The independent observer also had no accepted poses. Gazebo SceneBroadcaster fills Pose.name, but the Jazzy ros_gz TransformStamped converter reads child_frame_id from each pose header. The generated x500_flow model now has a PosePublisher configured for only the model pose, supplying frame headers and simulation timestamps; the bridge consumes its /model/x500_flow_0/pose channel. Ground truth remains independent of PX4 and is never fed into the controller.

The optional GStreamer H.264 encoder was removed from the generated world; the ROS camera and optical-flow sensor remain enabled at their existing resolution and rate. Generated cage/tag visuals do not cast shadows. These reduce unused rendering work; an improvement in real-time performance must be measured in CI.

References: https://github.com/gazebosim/ros_gz/blob/jazzy/ros_gz_bridge/src/convert/geometry_msgs.cpp and https://github.com/gazebosim/gz-sim/blob/gz-sim8/src/systems/pose_publisher/PosePublisher.cc . Full SITL acceptance, hardware and classroom pilot remain unconfirmed.

Local regression check, 3 December 2026: 157 passed, 4 SITL-dependent modules skipped in 44.78 seconds. JUnit: artifacts/local-tests.xml. This does not establish real-flight acceptance. GitHub run 46960012207 unit tests and strict documentation build passed; SITL is still in progress at this update.

Run 46960012207 finished unsuccessfully before flight collection. Artifact 15654336073 (SHA256 a68302937020df35f6cee72651c13dc380bf07a2346d328618b5354317170ad6) contains a 14.736-second PX4 ULog; position/estimator messages did not appear within the readiness deadline. Blockly and Pi package workflows passed. No flight case passed.

Floor rendering follow-up: batch non-colliding decorative boxes into three OBJ visuals by material. Preserve all six faces, coordinates, colors and normals; cage collisions and camera/sensor rates remain unchanged. Five targeted tests passed, including bounds and outward winding checks. Performance and real rendering remain pending Linux SITL verification.

Startup diagnosis follow-up, 3 December 2026: push run 47073734362 was cancelled; PR run 47073743656 completed with a readiness failure before any flight. Unit/docs, Blockly and Pi payload passed. Floor batching did not establish healthy telemetry; position and estimator channels still had no received sample. Add bounded, read-only Gazebo IMU/stats/model-pose and PX4 uORB/module snapshots before cleanup on failure. Add OBJ material files to resolve missing-material warnings. Seven targeted world/environment/log-export tests and shell syntax checks passed. No relaxation of readiness or flight limits.

4 December 2026: PR run 47174974729 on afa7100 failed at takeoff_land readiness. Its read-only snapshots confirm zero IMU data gaps, a running EKF with valid attitude/local position and optical-flow fusion; this is no longer evidence of absent sensors. Gazebo stats advanced from 29.972 to 30.476 simulation seconds while real time advanced from 138.012744660 to 140.770429882 seconds (0.183 average real-time factor). Slow state channels exceed the unchanged one-second wall-clock freshness limit. Disable global scene and directional-light shadow maps, previously still active despite disabling decorative shadow casting. Five targeted world/environment tests passed. Camera rates/resolution, physics, watchdogs and freshness limits are unchanged. Performance improvement and all ten flight cases remain unverified until the next Linux run.

CI build bottleneck, 4 December 2026: run 47296289706 reached image export but exceeded the 2400-second build deadline before simulator execution. Its failure does not test the shadow change. CI now builds the current checkout with Buildx/GitHub layer caching, loads the explicit local Compose image tag, and then invokes the existing acceptance runner with --skip-build. Nothing is published to a registry; all ten flight cases and the 900-second flight-stage limit remain required. The first cold build may still take tens of minutes; cache speedup is unverified until populated and reused.


## Hosted runner storage and raw IMU startup, 7 December 2026

Run 47331294057 on f3f0c5 failed importing the built image with `no space left on device`; no flight tests ran. Removing unused SDKs and tool caches only on the disposable GitHub-hosted SITL runner resolved this: run 47646606136 on ad5fdb1 completed image build/load and simulator startup. Unit/docs, Blockly and Pi payload passed. SITL still failed readiness before flight collection. Artifact 15987747493 SHA256: 564c4f25e8ce0e73a7947e8c6b4c12c94e3d35fad096e92d53c22fbc24a56485.

The artifact contains current raw sensor_accel and sensor_gyro samples, but vehicle_imu was never published, selected sensor IDs stayed zero, and EKF update count remained zero. This differs from the earlier run with a working EKF and stale low-rate channels; neither failure proves flight acceptance.

Candidate 31ab3f4 adds a bounded startup gate before PX4 consumers: two advancing nonzero raw accel/gyro timestamps with populated device IDs must be observed. The pinned upstream startup script is copied with one checked insertion point; original source and arming/freshness/flight limits remain unchanged. The gate addresses a suspected clock/sensor startup race, not a confirmed root cause. Four dedicated gate tests and 22 combined startup/world/acceptance tests passed locally. Real PX4 verification: https://github.com/bulanlab/zymyr/actions/runs/47688925994 (pending at this update).


Run 47688925994 exposed a missing PX4 resource directory when using the custom startup script. Commit a161db1 supplies the explicit compiled etc directory. Run 47690208726 then built successfully, observed advancing raw IMU, and reached healthy aligned estimator/position readiness. The first takeoff was refused with STALE_TELEMETRY 18 ms after command start: land-detection data was already 0.989 seconds old at preflight. No successful flight is claimed. Artifact 16005143563 SHA256: 089e6d465c7209a4f22827bcfaf3848fa8511a92f93a7960a5d0558114a11edf. Unit/docs, Blockly and Pi payload passed.

The next candidate uses a custom SITL-only PX4 publication profile: Commander, LandDetector and EKF status publish their current state every 50 ms of simulation time, and four slow DDS status channels allow 20 Hz. This addresses low-rate native publication under slow simulation without replaying cached messages or changing wall-clock freshness, arming, estimator, or flight limits. The patch validates every pinned-source anchor before any write; unsupported source layouts fail the build. Its manifest is saved in build-manifest/sitl-telemetry-profile.json. This is not stock PX4 hardware validation; the hardware telemetry contract remains open. All ten real flight cases remain required.


## Native publication result and missing ground station

Run 47824351364 on 35cd476 compiled and loaded the custom PX4 profile. Healthy telemetry was reached; the first takeoff remained active for the full unchanged 45-second command deadline without STALE_TELEMETRY. PX4 repeatedly refused arming with `Preflight Fail: No connection to the GCS`; the supervisor then requested landing with TIMEOUT. No flight passed. Artifact 16065034794 SHA256: 8bbff6b1eb5343eb6d1383de53e9170fbdece091f12d88b0c40f77770ce84ee6. Code checks: 162 passed, 4 separate SITL modules skipped; strict docs, Blockly and Pi payload passed.

The next candidate supplies the missing headless ground monitor on the pinned PX4 GCS MAVLink channel (loopback UDP 14550). It receives genuine PX4 status and warnings, checks that the mission service and its PX4 executor respond, and advertises its GCS heartbeat from that same loop. It sends no arming, parameter or flight commands. Missing/wrong autopilot identity, stopped receive traffic, missing autopilot heartbeat, or a failed service stop the monitor; it is a required process whose exit fails the test run. Existing PX4 arming/data-link-loss checks are preserved. This is automated SITL infrastructure, not a hardware operator station or manual takeover validation.

Local validation: 21 ground-monitor/raw-IMU/readiness tests passed on Python 3.12; shell syntax and whitespace checks passed. A separate real pymavlink 2.4.50 UDP round trip verified GCS identity and cessation after a deliberate service failure. The peer in that protocol test was a test sender, not PX4; Linux SITL acceptance remains required. The image already contains pymavlink 2.4.50 in its recorded PX4 environment; no dependency or compiler change is needed.

Protocol reference: https://mavlink.io/en/services/heartbeat.html . In particular, heartbeat must stop when the sending component is faulted; it is not sent by an independent keepalive thread.


Run 48023315442 on dec557c: image build, 174 unit tests (four separate SITL modules skipped), strict docs, Blockly and Pi payload passed. The GCS monitor established the connection: PX4 reports Ready for takeoff and Armed by external command. After 2.397 wall seconds the supervisor aborted the first takeoff with STALE_TELEMETRY and requested landing. Independent Gazebo height stayed at ground level; arming is not takeoff acceptance. Artifact 16150822495 SHA256: 499a8542a1a2c09100a9d2b64e0b6d191dfdff2e6bbab0609c52409efbbf42ad.

ULog contains continuing estimator/position messages through 17.596 simulation seconds, but its last battery_status is 15.252 seconds, exactly the arm transition; this alone does not establish the reason for stopped reception. Add timestamped per-channel diagnostics to the existing ground monitor and native battery/status/land snapshots to failure collection. These are read-only observations; no safety or publication behavior changes in this diagnostic candidate.


## Ground map acquisition before arming, 8 December 2026

Diagnostic run 48088775858 on 3694232 passed image build, 174 unit tests (four separate SITL modules skipped), strict docs, Blockly and Pi payload. It did not reproduce the earlier battery freshness failure. First takeoff instead aborted after 35.048 wall seconds with POSITION_INVALID. PX4 accepted arming and reported takeoff; independent Gazebo model height rose only 0.115 m above its initial level, not the required mission height. No flight case passed. Artifact 16181712266 SHA256: 1320a4a765f661e2151fb0e3bad2fa4723ba01c5e43585b51bc2712120b152ed.

ULog shows cs_ev_pos first becoming true at 29.212 simulation seconds, simultaneously with xy_reset_counter changing from 2 to 3; xy/z validity and tilt/yaw alignment stayed true. Camera map observations first appear immediately before this reset. The active-flight reset latch therefore correctly rejected the position-frame change. The prior STALE_TELEMETRY failure remains intermittent/unresolved, not fixed by diagnostic logging.

The configured 0.30 m central tag cannot fit the camera vertical field of view at the grounded x500 camera height (about 0.12 m above the tag). Change only launch tag 0 to 0.12 m; other tags remain 0.30 m. The shared map file feeds both generated floor geometry and localization scale. SITL readiness now requires fresh map observations and actual PX4 external-position fusion with unchanged reset counters for two wall seconds before dispatching tests. Missing observations/fusion or any reset restarts the wait; active-flight reset rejection and all freshness/flight limits remain unchanged. This deliberately makes preflight stricter.

Projected-pixel tests using the configured tag and camera intrinsics detect tag 0 from ground through 1.4 m camera height and demonstrate clipping of the old tag on the ground. These are synthetic camera geometry checks, not Gazebo rendering or hardware proof. Twenty-three targeted vision/readiness tests passed locally. Real rendering, stable ground fusion and all ten flight cases still require the next Linux run. Existing printed maps must not be reused at the wrong scale: regenerate tag 0 from config/markers.json (black tag edge 120 mm, quiet margin additional). Hardware field of view and mounting height require separate validation.


## SITL flight command versus Gazebo motion, 9 December 2026

Run 48245126588 on cf6df1c built the image and passed unit/docs, Blockly, and Pi payload checks. The first real-SITL case still failed: after the stricter preflight acquired external-vision fusion with stable counters, PX4 armed and later reported takeoff, but the independent Gazebo model pose stayed at z=-0.0130001846 for all 552 mission samples. The command timed out after 45.007 wall seconds; there was no accepted flight. Artifact 16255379293 SHA256: 041891020cea653e783fba6cf302b6dbf1ca3138ce5b2335b9d2d644830288b6. PX4 ULog shows an offboard z target of -0.8 m, local position descending in NED to about -0.5 m, and motor outputs rising to about 0.71. Gazebo logs show four motor plugins listening on x500_flow_0/command/motor_speed. These facts do not establish that the physical model moved; PX4's internal height and external Gazebo model pose disagree.

The next diagnostic adds bounded Gazebo motor-command and world-pose snapshots on failure. Do not substitute PX4 internal position for independent motion or relax the 45-second command deadline. Determine whether motor commands reach Gazebo, whether the base link moves while model pose remains static, and whether the vehicle has an unintended physical constraint.

## Доведение SITL, 10 декабря 2026 (ветка claude/sitl-completion)

Продолжение работы Codex из PR #1 (`47b9b5b`) в отдельной ветке; ветка Codex не менялась. Причины сбоев, изменения и что не переносится на аппарат: `docs/SITL_COMPLETION.ru.md`. Ограничения supervisor (45 с на команду, допуск 0,12 м, lease 2 с, геозона, скорости, latch при сбросе EKF, свежесть телеметрии) не менялись.

Ход прогонов `sitl` в GitHub Actions (обязательно 10 случаев):

| Коммит | Итог |
| --- | --- |
| `98e70a1` | Первый реальный отрыв модели Gazebo после расчёта тяги висения; затем потеря EV и сброс EKF |
| `457b12f` | Впервые пройден `takeoff_land` |
| `8bd1466`, `474bd42` | Пройдены все четыре миссии; падала потеря клиента |
| `f0af720` | 6 из 10; `Battery unhealthy` после arming: `battery_simulator` перестал запускаться |
| `70ad889` | Резервное пробуждение `battery_simulator` сработало (в журнале PX4 есть предупреждение); 7 из 10, урок 1 не прошёл по рубрике посадки |
| `a67dae8` | 9 из 10; урок 2 не прошёл по рубрике взлёта |
| `997c40b` | Сбор тестов сломан моей правкой (параметризация `test_mission`), исправлено в `850930d` |
| `850930d` | 6 из 10; взлёт из угла после `find_marker`: на подъёме пропали все метки, `POSITION_INVALID` |
| `a8e2ac9` (кластеры углов) | 9 из 10; урок 3 не прошёл: запись попытки отбрасывала наблюдения меток старше 0,1 с |
| `479ed8c` | 4 прошли; взлёт из угла в тесте потери клиента не уложился в 45 с (`TIMEOUT`): EKF дошёл до 0,8 м примерно за 16 с симуляции при RTF около 0,4 |
| `19f7453` | 8 прошли, включая потерю клиента со взлётом из угла; урок 2 не стартовал: после урока 1 аппарат сел в (0,034, −0,035) м, и метка 0,12 м в центре не была видна целиком |
| `a62508c` (кластер в центре) | 7 прошли; урок 1: сразу после arming на земле прервался поток EV (около 250 мс), EKF сбросил позицию, `POSITION_INVALID` |
| `856faa8` (ULog с момента загрузки) | Не запущен: GitHub Actions отказал в запуске заданий из‑за ограничения оплаты или лимита расходов аккаунта |

| `34795ef` (тот же коммит, ручной запуск 48695732031 после временного открытия репозитория) | **10 из 10 прошли** за 7 мин 50 с, job `sitl` и `unit` — success: https://github.com/bulanlab/zymyr/actions/runs/48695732031/job/149784436842 |

| `3f93fb2` (контрольный, только документация) | 4 прошли; потеря клиента: после посадки в углу PnP отклонял каждый кадр с метками 1 и 32, фиксации не было |

| `4ef0c8b` (запасное решение PnP) | **10 из 10 трижды подряд**: push-прогон 48730450688 (job 149798207579, затем перезапуск 149806523869) и pull_request-прогон 48730457466 (job 149798230260). Blockly и Raspberry Pi — success |

Итог: все 10 обязательных SITL-случаев прошли в настоящем PX4/Gazebo в GitHub Actions четыре раза: один раз на `34795ef` и три раза подряд на `4ef0c8b`. Это четыре миссии, потеря клиента, цель вне геозоны, отсутствующая метка и уроки 1–3. Единственный сбой между ними (контрольный прогон `3f93fb2`) разобран и исправлен в `4ef0c8b`. Локально: 222 passed, 4 skipped (`pytest -m 'not sitl'`, Python 3.12). Это результаты симулятора, а не приёмка аппарата.

Прогон `bb92309` (merge PR #3 в ветку Codex): push-прогон 10/10 прошёл. В pull_request-прогоне 48738485366 упал первый тест `takeoff_land`: полёт успешен, но первая поза независимого наблюдателя пришла через 0,59 с после команды при пороге 0,5 с. Наблюдатель только что подписался на поток. Исправлено в `claude/sitl-observer-warmup`: перед полётом тест ждёт непрерывного потока поз (1,5 с без пропусков больше 0,25 с). Сама проверка покрытия 0,5 с не менялась.

## Программная приёмка M01–M09, фото, M07, релиз Pi — 12 декабря 2026 (ветка claude/product-completion)

Прогон `a6e1724`: https://github.com/bulanlab/zymyr/actions/runs/48972340899 — `sitl` success. Это 19 обязательных SITL-случаев: 10 прежних и 9 новых в `sim/checks/test_safety.py`. Затем проходит браузерная стадия M07 с независимой проверкой по Gazebo. Unit: 286 passed, 8 skipped; Blockly и Raspberry Pi зелёные.

Измерено по независимой траектории Gazebo (время симуляции):
- **M01.** Цель (0,3; −0,3; 0,8) → Gazebo (0,300; −0,291–−0,296); yaw π/2 → 1,489–1,580 по Gazebo. Оценка и Gazebo расходятся на 1–19 мм. Камерная поза и Gazebo: медиана 2–8 мм. Возраст кадра до позы: p95 24 мс.
- **M06.** Шар LED в Gazebo действительно красный, зелёный, синий (сцена Gazebo, не ответ HTTP).
- **Фото.** 640×480 JPEG; на снимке ArUco ID 0, 9–24, 45–48; кадр 0,07–0,24 с. Видео «штамп кадра → браузер»: p50 354–368 мс, p95 541 мс при 2 кадрах/с в CI.
- **M09.** Горизонталь 0,482–0,484 м/с при лимите 0,5; перелёт 5–10 мм; пик 1,479–1,488 м при лимите 1,5. Подъём 0,479–0,522 м/с: кратковременно до 4 % выше 0,5, тест допускает до 0,55. Спуск 0,432–0,438 м/с. Запас до стены в худшей точке геозоны 0,205–0,21 м.
- **M08.** Пустая и прерванная попытки: unassessable, источник PX4Backend, причина USER_STOP.
- **M02.** Остановка процесса камеры на 1,5 с: устаревших поз нет (возраст после восстановления до 0,09 с), скачка нет, POSITION_INVALID и посадка.
- **M05.** Внешнее переключение PX4 в Land: TAKEN_OVER, команды отклонены (STOP_LATCHED), offboard до посадки не возвращается. Режим Hold в этом SITL недоступен, потому что нет GPS.
- **M04.** Отказ батареи командой PX4 `failure battery off` (`SYS_FAILURE_EN=1` только в SITL). На земле: BATTERY_LOW у супервизора. В воздухе: BATTERY_LOW и посадка. Отказ снимается сразу после реакции супервизора. Если PX4 при выключенных моторах доходит до EMERGENCY, он запрашивает отключение и зависает в бесконечном цикле: в двух прогонах из-за этого остановилась вся телеметрия. Это поведение PX4 SITL, не нашего кода.
- **M03.** Процесс сервиса убит в воздухе: PX4 сам переходит в Land (`COM_OF_LOSS_T` 0,5 с, `COM_OBL_RC_ACT` 4) и садится за 13,5–23,6 с настенного времени. Сервис и наземный монитор перезапускаются только для этого теста.
- **M07.** Три урока из браузера passed; «Стоп», закрытие вкладки и потеря HTTP заканчиваются посадкой. Gazebo подтверждает полёты и финал на земле.

Найдено и исправлено по ходу:
- **Признак сброса EKF.** После сброса EKF в полёте позиция оставалась невалидной навсегда. Теперь признак снимается сбросом оператора, который разрешён только на земле с выключенными моторами.
- **Причина остановки.** Закрытие сессии во время посадки затирало первую причину USER_STOP. Теперь сохраняется первая.
- **Ложная «потеря управления».** Редкий CONTROL_LOST при взлёте (два раза примерно за 15 прогонов). Причина: `status` и диагностика бэкенда выполнялись под блокировкой цикла управления, а `count_publishers` (запрос графа ROS) иногда медлит. Наземный монитор шлёт `status` 4 раза в секунду. Цикл супервизора пропускал 0,5 с, и сторожевой таймер бэкенда садил дрон. Теперь диагностика идёт вне блокировок, результат кешируется на 2 с. Сторожевой таймер и его порог 0,5 с не менялись. Тест воспроизводит зависание диагностики.
- **Случайный таймаут Blockly.** Тест редактора на тестовом бэкенде упал по таймауту 30 с и прошёл при повторе.

### Итог ветки claude/product-completion

На коммите `fe78204` два независимых прогона (push 48984460956 и pull_request 48984464852) прошли полностью: 19/19 SITL-случаев, браузерная проверка M07 против PX4 и независимая проверка Gazebo; Blockly и Raspberry Pi зелёные. Unit: 287 passed, 8 skipped.

Последние исправления стабильности, найденные повторными прогонами:
- **Блокировка цикла управления.** Диагностика больше не держит блокировку цикла управления (иначе случался ложный CONTROL_LOST).
- **M04.** Отказ батареи снимается сразу после реакции супервизора: зависание PX4 при EMERGENCY с выключенными моторами больше не возникает.
- **Процесс камеры в SITL.** Он запускается только на время теста фото: постоянно включённый, он разрывал поток кадров локализации.

Это результат симулятора, а не приёмка аппарата.

## Три уровня программирования — 13 декабря 2026

Ветка `claude/editor-redesign` (PR #7), коммит `dae9846`. Прогон pull_request 49019894428: 20/20 SITL-случаев, браузерная проверка нового редактора против PX4 (M07), Blockly, Raspberry Pi. Unit: 298 passed, 3 skipped.

- **M10, ROS 2 для студентов.** Команды `ros2` CLI через `/zymyr/student/*`: подъём модели в Gazebo на 0,485 м (высота 0,8 м по карте), цель (0,3; 0,3) достигнута — по Gazebo (0,298; 0,304). Цель за клеткой (5,0; 0,3) отклонена супервизором, дрон остался в (0,297; 0,306), после этого посадка и снятие с охраны.
- **M04.** Ожидание отчёта PX4 о пустой батарее увеличено с 15 до 45 с (раньше уходило 12–13 с при низком real-time factor). Порог супервизора 25 % не менялся.
- **Наблюдение.** В push-прогоне 49019887965 (попытка 1) урок 03 один раз завершился CONTROL_LOST. Супервизор не обновлялся дольше 0,5 с, сработал сторожевой таймер моста, и PX4 сам посадил дрон. Защита отработала как задумано, но из-за этого урок не засчитан. Причина остановки не найдена. Повтор этого же прогона (попытка 2) прошёл 20/20.

Это проверка в симуляторе, а не приёмка аппарата.

## Подготовка к полёту, учитель, курс, SD-карта — 14 декабря 2026

Ветка `claude/flight-readiness` (PR #8). Прогоны 49238959799 (pull_request) и 49238950489 (push): по 23/23 SITL-случая, браузерный редактор против PX4, Blockly, Pi. Unit: 323 passed.

- **Подвисание супервизора.** Цикл управления каждые 20 мс записывал на диск весь журнал событий. Запись теперь идёт в отдельном потоке, а медленные циклы отмечаются событием `loop_stall`. Пароль учителя (PBKDF2, около 0,5 с) больше не проверяется под блокировкой управления.
- **M11.** Проверка перед взлётом на PX4 прошла все пункты, кроме видео: в SITL камера включается только по запросу. Этап `hover_low` (0,5 м) удержан в допуске 0,12 м и закончился посадкой, которую подтвердил Gazebo.
- **Уроки 04 «Патруль» и 05 «Обход меток».** Эталонные решения проходят серверную оценку в PX4/Gazebo.
- **SD-карта.** В CI проверены сборка файлов первой загрузки и запись в FAT-раздел тестового образа. Загрузка на настоящем Pi 5 ещё не проверялась.

Это проверка в симуляторе, а не приёмка аппарата.
