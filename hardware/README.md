# BULAN ZYMYR hardware integration

RU: Комплект для инженера первого прототипа. `WIRING.ru.md` — соединения и ограничения; `BENCH.ru.md` — программа стенда; `harness.json` — 21 кабельная сборка с открытыми полями. Русский инженерный выпуск; полные переводы инструкций kk/en ещё не выпущены. Аппаратные испытания не выполнены.

KK: Алғашқы прототип инженері үшін жинақ. `WIRING.ru.md` — қосылыстар; `BENCH.ru.md` — стендтік тексеру бағдарламасы; `harness.json` — 21 кабель жинағы. Толық нұсқаулық әзірге орыс тілінде. Аппараттық сынақтар өткізілген жоқ.

EN: First-prototype engineering package. `WIRING.ru.md` describes connections; `BENCH.ru.md` defines bench checks; `harness.json` lists 21 cable assemblies with unresolved manufacturing fields. Full engineering instructions are currently Russian only. Hardware acceptance has not been performed.

## Manifest verification

```bash
python3 tools/check_harness.py hardware/harness.json
python3 tools/check_harness.py hardware/harness.json --release
```

The first command reports open fields while validating structure. The second intentionally returns exit code 1 until all required manufacturing fields are completed. Neither command verifies electrical compatibility, checks measurements, or authorizes flight. References to test reports must point to actual evidence reviewed by the responsible engineer.

The existing CAD brief is `artifacts/cad/BULAN_ZYMYR_CAD_TZ_v1.0_RU.docx`. No dimensions or component choices in that brief were silently changed by this package. An integrated RGB module, branch protection device and final power distribution design remain unresolved.
