"""Read-only readiness report; never arms or changes flight parameters."""
import json
from zymyr import Drone, FlightError

if __name__=="__main__":
    try:
        status=Drone()._request("status")
        print(json.dumps(status,indent=2,ensure_ascii=False))
        raise SystemExit(0 if status['telemetry_fresh'] and status['position_valid'] else 1)
    except FlightError as exc:
        print(json.dumps(dict(code=exc.code,message=str(exc))))
        raise SystemExit(1)
