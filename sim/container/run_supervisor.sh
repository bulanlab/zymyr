#!/usr/bin/env bash
# Run the mission service for SITL. An unexpected exit still ends the whole run,
# exactly as before. Only the supervisor-loss acceptance test (M03) may stop it on
# purpose: it first creates $control/allow-stop, kills the service, checks that PX4
# lands on its own, then creates $control/restart to bring the service back.
set -u
control=/opt/zymyr/logs/supervisor-control
mkdir -p "$control"
rm -f "$control/allow-stop" "$control/restart" "$control/pid"
echo 0 > "$control/generation"
while true; do
    python3 -m zymyr.server "$@" &
    child=$!
    echo "$child" > "$control/pid"
    wait "$child"
    status=$?
    if [[ ! -e "$control/allow-stop" ]]; then
        exit "$status"
    fi
    echo "SUPERVISOR STOPPED ON PURPOSE (status $status); waiting for restart" >&2
    for _ in $(seq 1 1800); do
        [[ -e "$control/restart" ]] && break
        sleep 0.1
    done
    if [[ ! -e "$control/restart" ]]; then
        echo "No restart requested after a deliberate stop" >&2
        exit 1
    fi
    rm -f "$control/allow-stop" "$control/restart"
    echo $(( $(cat "$control/generation") + 1 )) > "$control/generation"
    echo "SUPERVISOR RESTARTING" >&2
done
