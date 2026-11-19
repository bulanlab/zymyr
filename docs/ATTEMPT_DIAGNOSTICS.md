# Attempt diagnostics / Диагностика попытки / Әрекет диагностикасы

Updated / Обновлено / Жаңартылды: 2026-11-18.

The report lists evidence_issues in the assessment and issues in exported evidence. These codes explain why evidence cannot establish success. They do not attribute blame to the student.

В оценке поле evidence_issues, а в журнале поле issues объясняют, почему данные не позволяют подтвердить успех. Они не означают, что виноват ученик. Признак проблемы сохраняется до новой попытки: восстановление связи не восстанавливает утраченный участок журнала.

Бағалаудағы evidence_issues және журналдағы issues өрістері нәтижені неге растауға болмайтынын көрсетеді. Бұл оқушының кінәсін білдірмейді. Байланыс қалпына келсе де, жоғалған деректер қалпына келмейді; белгі жаңа әрекетке дейін сақталады.

| Code | English | Русский | Қазақша |
| --- | --- | --- | --- |
| INVALID_TELEMETRY | Invalid or stale position evidence | Данные позиции неверны или устарели | Позиция деректері жарамсыз немесе ескірген |
| SAMPLE_GAP | More than 0.5 seconds between recorded samples | Между сохранёнными отсчётами более 0,5 с | Сақталған өлшемдер аралығы 0,5 с-тан артық |
| CLOCK_REVERSED | Evidence clock moved backwards | Время журнала пошло назад | Журнал уақыты кері жылжыды |
| INVALID_CLOCK | Nonfinite clock value | Некорректное значение времени | Уақыт мәні жарамсыз |
| MISSION_INTERRUPTED | Mission stopped or control interrupted | Миссия остановлена или управление прервано | Миссия немесе басқару үзілді |
| COMMAND_FAILED | Command did not complete successfully | Команда не завершилась успешно | Пәрмен сәтті аяқталмады |
| SAMPLE_CAPACITY | Sample capacity reached | Достигнут предел записи измерений | Өлшемдерді сақтау шегіне жетті |
| MARKER_CAPACITY | Marker observation capacity reached | Достигнут предел наблюдений меток | Маркер бақылауларын сақтау шегіне жетті |
| COMMAND_CAPACITY | Command event capacity reached | Достигнут предел событий команд | Пәрмен оқиғаларын сақтау шегіне жетті |

## Developer investigation / Разбор разработчиком / Әзірлеуші тексеруі

For gaps, inspect host scheduling, backend update rate and connection logs. Do not increase safety timeouts just to make a test pass. A browser error alone does not prove telemetry loss; inspect backend evidence. For clock errors, verify all adapters use the same monotonic clock domain. For capacity limits, split the exercise or design a bounded persistent recorder before extending mission length. Limits currently allow 10000 samples, 1000 marker observations and 400 command events. Repeated identical codes are deduplicated.

При пропусках проверьте нагрузку компьютера, частоту обновлений backend и журналы связи. Не увеличивайте защитные тайм-ауты ради зелёного теста. Ошибка браузера сама по себе не доказывает потерю телеметрии: нужны данные backend. При ошибках времени проверьте единый источник монотонного времени. При переполнении разбейте упражнение или разработайте ограниченное постоянное хранилище. Текущие пределы — 10000 измерений, 1000 наблюдений меток и 400 событий команд; одинаковые коды не дублируются.

Деректер үзілгенде компьютер жүктемесін, backend жаңарту жиілігін және байланыс журналын тексеріңіз. Тест өтуі үшін қауіпсіздік күту уақытын ұлғайтпаңыз. Браузер қатесі телеметрия жоғалғанын өздігінен дәлелдемейді. Уақыт қатесінде адаптерлердің бір монотонды уақыт көзін қолдануын тексеріңіз. Сыйымдылық шегінде жаттығуды бөліңіз немесе шектеулі тұрақты сақтау жүйесін жасаңыз. Қазіргі шектер: 10000 өлшем, 1000 маркер бақылауы, 400 пәрмен оқиғасы.

Controlled clocks are used in teacher unit tests; HTTP integration tests still use real time. Run them separately from browser workload. These diagnostics and tests do not replace PX4/Gazebo or hardware acceptance.
