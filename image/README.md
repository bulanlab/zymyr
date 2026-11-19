# Raspberry Pi bench package / Стендовый пакет / Стендтік жинақ

RU: Реализован пакет диагностики для Ubuntu 24.04 arm64 на Pi 5: сборка архива, проверка целостности, установка и таймер systemd. Это **не загрузочный образ SD и не полётный программный комплект**. ROS 2, DDS Agent, камеры и полётные службы этим установщиком не устанавливаются. Проверка на реальном Pi ещё не выполнена.

KK: Pi 5 үшін Ubuntu 24.04 arm64 диагностикалық жинағы жасалды: мұрағат құрастыру, тұтастықты тексеру, орнату және systemd таймері. Бұл **SD картасының жүктелетін образы немесе ұшу бағдарламалық жинағы емес**. Нақты Pi құрылғысында тексеру әлі жүргізілген жоқ.

EN: Diagnostics package for Ubuntu 24.04 arm64 Pi 5: deterministic archive builder, integrity checks, installer and systemd timer. This is **not a bootable SD image or flight software distribution**. ROS 2, DDS Agent, camera and flight services are not installed here. Real-Pi acceptance is pending.

## Build and inspect

From the repository root:

```bash
python3 image/build_bench.py
sha256sum artifacts/zymyr-pi-bench.tar.gz
```

Compare with the accompanying `.sha256` file. The archive is deterministic for identical inputs and compression runtime; this is not a guarantee of identical bytes across different Python/zlib versions. Hashes detect corruption, not malicious replacement: use a trusted source for the package and installer.

## Install on the bench Pi

Ubuntu 24.04 arm64 must already be installed, updated and booted on the Pi 5. Keep propellers removed. Transfer the archive and checksum using the developer's normal secure file-transfer process; no cloud credentials are required by this package.

```bash
sha256sum -c zymyr-pi-bench.tar.gz.sha256
tar -xzf zymyr-pi-bench.tar.gz
python3 zymyr-bench/install_bench.py zymyr-bench
sudo python3 zymyr-bench/install_bench.py zymyr-bench --apply
sudo systemctl start zymyr-health.service
sudo systemctl status zymyr-health.timer --no-pager
sudo cat /var/lib/zymyr-health/latest.json
```

The first installer command only prints the plan and validates the payload. Applying refuses non-Pi-5 / non-Ubuntu-24.04 / non-arm64 hosts and existing installation paths. Root access is needed only for installation and service administration. The service runs with a dynamic unprivileged user; state files are private. No firewall, Wi-Fi, GPIO, UART overlay, boot configuration, PX4 parameters or serial devices are modified.

The service runs once per timer activation, first about 30 seconds after boot and then about every 30 seconds. It inventories device names without opening cameras or serial ports. It does not store environment variables, SSIDs, passwords or USB serial numbers. A matching host profile does not establish voltage stability, sensor health or flight readiness; `flight_ready` is always false.

## Verification on the target

1. Confirm model and OS in the JSON; inspect temperatures and video device names.
2. Check timer and service status; reboot and confirm the report timestamp advances.
3. Confirm a malformed/missing sensor file does not break the report.
4. Confirm the service runs without root privileges and report access requires the intended administrator.
5. Run the electrical bench programme independently: `hardware/BENCH.ru.md`.

A stale report is not a healthy system. Check service logs with `sudo journalctl -u zymyr-health.service -n 100 --no-pager`. Do not include unrelated system journals or credentials when sharing results.

## Remove or recover

Stop the timer and service before removing files:

```bash
sudo systemctl disable --now zymyr-health.timer
sudo systemctl stop zymyr-health.service
sudo rm /etc/systemd/system/zymyr-health.timer /etc/systemd/system/zymyr-health.service
sudo rm /opt/zymyr-bench/health.py
sudo systemctl daemon-reload
```

Preserve `/var/lib/zymyr-health` evidence if needed; systemd may manage its backing directory under `/var/lib/private`. Do not recursively remove unrelated directories. If installation fails part-way, inspect these three known destination files, remove the partial installation using the same procedure (some files may be absent), then retry with the verified package. Updates deliberately refuse silent overwrites.

## Remaining work for the flight image

- Pin an official Ubuntu Pi image checksum and package snapshot; build the actual bootable media and test restore.
- Install pinned ROS 2 Jazzy, compatible PX4 messages and uXRCE-DDS Agent; verify UART mapping on the actual Pi.
- Add UVC capture, stable camera identity, calibration, time alignment and bandwidth validation.
- Separate hardware configuration from SITL. Never set `ZYMYR_SITL=1` on hardware to bypass the current SDK gate.
- Complete supervised flight startup and shutdown without automatic mission restart; verify independent PX4/RC failsafe.
- Measure boot time, power, thermal limits and power-loss recovery on the device.

References: [ROS 2 Jazzy Ubuntu installation](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html), [PX4 uXRCE-DDS](https://docs.px4.io/v1.17/en/middleware/uxrce_dds). These are integration references, not evidence of a completed image build.
