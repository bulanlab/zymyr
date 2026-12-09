# Blockly and local dashboard / Blockly и панель / Blockly және панель

RU: Добавлен редактор `http://127.0.0.1:8080/editor`: блоки взлёта, перемещения в карте, курса, LED и посадки; готовые первый взлёт и квадрат; проверка, экспорт Python, сохранение/загрузка миссии JSON и запуск последовательности через SDK API. Панель состояния — `/`. Основные команды и кнопки доступны на kk/ru/en; не все внутренние сообщения Blockly переведены, технические ошибки сервера пока английские. Редактор проверен на кинематическом test double, не в PX4/Gazebo. Работа на реальном дроне не принята.

KK: `http://127.0.0.1:8080/editor` редакторында көтерілу, карта бойынша қозғалу, бағыт, LED және қону блоктары бар. Python экспорттау, JSON миссиясын сақтау/ашу және SDK API арқылы іске қосу қолжетімді. Негізгі пәрмендер мен түймелер үш тілде. Blockly ішкі хабарламалары толық аударылмаған; сервердің техникалық қателері ағылшын тілінде. Тексеру кинематикалық test double көмегімен жасалды; PX4/Gazebo және нақты ұшу әлі тексерілмеген.

EN: `/editor` provides takeoff, map navigation, yaw, LED and landing blocks, first-flight/square templates, Python export, JSON save/load and execution through the SDK API. Primary controls are kk/ru/en; internal Blockly messages are not fully translated and server error details remain English. Browser checks use an explicit kinematic test double, not PX4/Gazebo or real hardware.

## Developer launch

```bash
export ZYMYR_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
python3 -m zymyr.server --backend test
```

The command above explicitly selects a test double. Open the editor locally and enter the token from the developer's shell environment. Never use this mode as evidence of flight acceptance. For the PX4 backend use the existing SITL launcher; the hardware gate is unchanged. Do not expose the service on a school LAN: classroom accounts, TLS gateway, role-based credentials and untrusted-code isolation are not implemented.

## Behaviour

- One connected sequence of 2–100 commands; exactly one takeoff first and one landing last.
- Server validation uses current supervisor limits; navigation is map ENU only and stays at least 0.3 m above the floor. Arrival and preflight still use runtime checks.
- Source Python is compiled from allowed data fields. The service process **never executes it with eval/exec**. The separate "Python program" panel sends Python (from blocks or typed) to `program_start`, which runs it in an isolated, resource-limited child process with a run-scoped credential; see docs/STUDENT_PYTHON_VIDEO.ru.md.
- Browser execution interprets the validated command list, acquires a control lease, renews it, waits for each command and releases ownership. This is not a Python interpreter.
- The captured sequence is fixed for the run. Closing/hiding the tab, heartbeat failure, command failure or the stop button interrupts progress and requests controlled landing. A lost request is not proof of landing; PX4/lease failsafe remains essential.
- After landing/abort, reset is a separate explicit action. No automatic restart.
- The displayed Python is invalidated when blocks change. Python downloads do not contain credentials.
- Python panel: run, output (64 KiB cap), stop (kills the program and latches landing), server lesson assessment, and the error line highlights its block when the program is unchanged from the blocks. Allowed modules: zymyr, math, time, random.
- Camera view polls `/video/frame` (~10 fps), shows an approximate latency (frame age at the server plus request time, not glass-to-glass) and hides stale frames. With `--backend test` it is a labelled synthetic test pattern, not a camera.
- OS-level isolation is a deployment option: `--sandbox-user` plus image/sandbox/zymyr-sandbox.nft (see image/sandbox/README.md). Started as root without it, the service disables student Python.
- Not yet: repeat/condition blocks, sandbox OS setup verified on the Pi, video verified with Gazebo or a real camera.
- Browser status is currently raw engineering telemetry. A classroom-facing translated status view remains to be designed and tested.

## Teacher limits

Set a separate `ZYMYR_TEACHER_PASSWORD` of at least 12 characters before starting the service. The dashboard `/` supports changes after landing/disarming and releasing ownership. Limits may be reduced or restored within the current profile; changes are in memory until restart. Passwords are not logged. This control does not isolate the server from an operator who controls its operating system.

## Tests and dependencies

`tests/test_mission.py` checks schema, command order, bounds, injection rejection and valid Python generation. HTTP tests verify current teacher limits and static-path isolation. `web/tests/editor.cjs` checks browser export, languages, rejection, execution and abort; it expects an **exclusive disposable test-backend server** and resets its state. Do not point it at a drone.

CI: `.github/workflows/web-editor.yml` installs pinned Playwright 1.62.1, starts the test backend and publishes evidence. Local execution may set `ZYMYR_BROWSER_CHANNEL=chrome` to use an installed Chrome in a separate temporary profile. Blockly is bundled locally, version 12.3.1, with licence and file hashes. Neither external CDN access nor user browser profiles are needed during normal editor use.

`artifacts/web/result.json` records local browser results. The screenshot is an engineering preview, not proof of physical flight or full accessibility review.


## Command coach / Помощник / Көмекші

The editor now displays local kk/ru/en hints from API acknowledgements and failures. It distinguishes accepted commands, completed commands and fresh landed/disarmed status. Network failures produce an unknown outcome. This is command feedback, not an automatic lesson grade: the telemetry adapter for `zymyr.feedback` is still pending. No external AI service or control authority is added. Browser checks cover localization, height errors, completion wording and network failure.


## Automatic lesson report

Select a lesson before running. After confirmed landing, the editor requests a server-owned report for the active session. Client-supplied evidence is ignored. Abort or incomplete evidence cannot pass. Python clients can call `drone.lesson_report(lesson, language)` after landing and before leaving the context. All three rubric IDs are supported; Blockly marker-observation blocks are not implemented, so use the Python marker example for lesson 3. Evidence is bounded and memory-only, replaced at the next acquire. This supersedes the earlier pending-adapter note; real PX4/Gazebo acceptance remains pending.


## Marker observation and attempt export

Blockly now supports `find_marker(id)` with integer IDs 0–49. The marker template visits fixture coordinates (0.6, 0.6), observes ID 1, then lands. It does not scan an unknown area; missing detection aborts the mission. Exported Python uses the same SDK observation API.

Download the last attempt as JSON after execution, including aborted attempts. The authenticated `attempt_report` API returns a server-owned snapshot before session release: assessment, source backend, evidence and current state. No control token is exported. If unreachable, the browser offers an explicit unknown-outcome stub with no evidence. Files are unsigned and may be edited; use for diagnosis, not trusted competition scoring. A snapshot taken during landing is not confirmation of subsequent landing. Save the file before starting a new attempt.


## Block-to-command mapping

Compiler errors expose a zero-based step_index. Validation highlights the matching block only while the workspace revision is unchanged. Running commands highlight their source block; edits clear the highlight. Attempt exports include a client_source snapshot with steps, Python and block/line mapping. It is explicitly browser-provided context, separate from backend evidence. failed_step records interruption location, not proven fault attribution. Python line numbers refer only to the exported snapshot.
