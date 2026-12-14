# SD-карта для Raspberry Pi 5

Готовая карта: Ubuntu Server 24.04 + ROS 2 Jazzy + агент Micro XRCE-DDS + релиз ZYMYR с проверкой здоровья. Всё ставится само при первой загрузке.

## Вариант 1. Без дополнительных программ (Windows, macOS, Linux)

1. Запишите на карту **Ubuntu Server 24.04 LTS (64-bit)** для Raspberry Pi через Raspberry Pi Imager. Настройки пользователя в Imager не задавайте.
2. На своём компьютере подготовьте файлы:
   ```bash
   python3 image/make_sd.py overlay --version 0.1.0 --ssh-key ~/.ssh/id_ed25519.pub \
       --wifi-ssid "Класс" --wifi-password "пароль-wifi"      # Wi-Fi можно не указывать
   ```
3. Скопируйте всё содержимое `artifacts/zymyr-sd-boot-0.1.0/` на диск `system-boot` карты с заменой файла `user-data`.
4. Вставьте карту в Pi 5 и включите. Первая загрузка с установкой занимает 15–30 минут, нужен интернет.

## Вариант 2. Готовый образ (Linux/macOS с mtools)

```bash
python3 image/make_sd.py image --version 0.1.0 --ssh-key ~/.ssh/id_ed25519.pub \
    --base ubuntu-24.04.x-preinstalled-server-arm64+raspi.img.xz --base-sha256 <SHA256 с ubuntu.com>
```

Получится `artifacts/zymyr-sd-0.1.0.img` и `.sha256`. Этот файл записывается через Imager («Use custom») или `dd` на любое количество карт. Контрольная сумма базового образа обязательна: так подменённый или повреждённый образ не попадёт на карту.

## Что происходит при первой загрузке

| Шаг | Что делается |
|---|---|
| check-board | Проверка, что это Pi 5, Ubuntu 24.04, arm64 |
| ros2-apt-source, ros2-jazzy | Официальный репозиторий ROS 2 и `ros-jazzy-ros-base` |
| dds-agent | `snap install micro-xrce-dds-agent` |
| zymyr-release | Проверка SHA-256 и установка релиза (A/B с откатом) |
| health-service | Таймер проверки здоровья раз в 30 секунд |

Ход установки: `ssh zymyr@zymyr.local`, затем `cat /var/log/zymyr-firstboot.log`. Итог: `/var/lib/zymyr/firstboot.json`; при ошибке там будет `"step": "failed"`.

Вход только по SSH-ключу, вход по паролю выключен. Полёты на PX4 по-прежнему заблокированы, пока команда сознательно не включит их после стендовых проверок. Дальше — `docs/FIRST_FLIGHT.ru.md`.

Проверено в CI: сборка файлов, синтаксис скрипта первой загрузки, запись в раздел FAT тестового образа. На настоящем Pi 5 первая загрузка ещё не проверялась.
