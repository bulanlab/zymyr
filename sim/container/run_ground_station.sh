#!/usr/bin/env bash
# The SITL ground monitor stops sending GCS heartbeats by exiting when the mission
# service disappears (that is its job). Any such exit still ends the whole run, except
# during the deliberate supervisor-loss test (M03): then it waits until the service has
# been restarted (run_supervisor.sh bumps "generation") and starts again.
set -u
control=/opt/zymyr/logs/supervisor-control
while true; do
    "$@"
    status=$?
    if [[ ! -e "$control/allow-stop" ]]; then
        exit "$status"
    fi
    generation=$(cat "$control/generation" 2>/dev/null || echo 0)
    echo "GROUND STATION STOPPED WITH THE SERVICE (status $status); waiting for restart" >&2
    for _ in $(seq 1 1800); do
        [[ "$(cat "$control/generation" 2>/dev/null || echo 0)" != "$generation" ]] && break
        sleep 0.1
    done
    if [[ "$(cat "$control/generation" 2>/dev/null || echo 0)" == "$generation" ]]; then
        echo "Mission service was not restarted after a deliberate stop" >&2
        exit 1
    fi
    # Give the restarted service time to answer before monitoring it again.
    for _ in $(seq 1 300); do
        python3 - <<'PY' 2>/dev/null && break
import json, os, urllib.request
request = urllib.request.Request("http://127.0.0.1:8080/api", data=json.dumps({"action": "status"}).encode(),
                                 headers={"Authorization": "Bearer " + os.environ["ZYMYR_TOKEN"]})
status = json.load(urllib.request.urlopen(request, timeout=1))
raise SystemExit(0 if status.get("telemetry_fresh") else 1)
PY
        sleep 0.2
    done
    echo "GROUND STATION RESTARTING" >&2
done
