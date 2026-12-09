# Изоляция ученического Python на уровне ОС

Статус: проверено в Linux-контейнере (root, nftables). **На Raspberry Pi и в образе стенда не проверялось.** Установщик стенда (`image/install_bench.py`) эти шаги пока не выполняет.

Без этих шагов ученические программы защищены только внутри Python (AST, ограниченные builtins, audit hook) и лимитами процесса. С ними ядро дополнительно ограничивает учётную запись и сеть. См. `docs/STUDENT_PYTHON_VIDEO.ru.md`.

## 1. Отдельная учётная запись

```bash
sudo useradd --system --no-create-home --home-dir /nonexistent \
     --shell /usr/sbin/nologin zymyr-student
```

У учётной записи не должно быть групп `video`, `dialout`, `gpio`, `i2c`, `spi` и других доступов к устройствам. Сервис запускает программы с `extra_groups=[]`, то есть без дополнительных групп. Интерпретатор Python и пакет `zymyr` должны быть доступны этой учётной записи на чтение. При старте сервис проверяет это и при ошибке не запускается.

## 2. Сетевые ограничения в ядре

`zymyr-sandbox.nft` разрешает учётной записи только TCP-соединение с `127.0.0.1:8080` / `[::1]:8080`. Всё остальное отклоняется: UDP и multicast (DDS/PX4), другие порты, внешние адреса. Если сервис работает на другом порту, измените `SERVICE_PORT`.

```bash
sudo install -m 0644 zymyr-sandbox.nft /etc/nftables.d/zymyr-sandbox.nft
sudo nft -f /etc/nftables.d/zymyr-sandbox.nft
sudo nft list table inet zymyr_sandbox
```

Чтобы правила загружались при старте системы, подключите файл в `/etc/nftables.conf` (`include "/etc/nftables.d/*.nft"`) и включите `nftables.service`. Правила применяются до запуска `zymyr-server`.

## 3. Запуск сервиса

Для смены пользователя нужен root или `CAP_SETUID`/`CAP_SETGID`:

```bash
sudo ZYMYR_TOKEN=... zymyr-server --backend px4 --sandbox-user zymyr-student
```

или в systemd-юните сервиса:

```ini
[Service]
User=zymyr
AmbientCapabilities=CAP_SETUID CAP_SETGID
CapabilityBoundingSet=CAP_SETUID CAP_SETGID
Environment=ZYMYR_SANDBOX_USER=zymyr-student
```

Под root без `--sandbox-user` сервис **отключает** запуск ученического Python и печатает `STUDENT PYTHON DISABLED`. Код ученика никогда не выполняется от root.

При отдельной учётной записи дополнительно действует `RLIMIT_NPROC=32`: SDK нужен поток heartbeat, а fork-бомба упирается в лимит.

## Проверка

```bash
sudo ZYMYR_SANDBOX_OS_TESTS=1 python -m pytest tests/test_sandbox_os.py -v
```

Тест временно устанавливает правила nftables для `nobody` и удаляет их после проверки. Без переменной `ZYMYR_SANDBOX_OS_TESTS=1` тест брандмауэра пропускается, а без root пропускаются и тесты учётной записи.

## Что не покрыто

- Файловая система ограничивается только правами Unix и audit hook. Отдельного mount namespace или read-only корня нет. Можно добавить `systemd-run`/`bwrap`, если это потребуется после проверки на Pi.
- Нет seccomp-фильтра системных вызовов.
- Время запуска процесса, расход памяти и работа правил nftables на Pi OS не измерялись.
