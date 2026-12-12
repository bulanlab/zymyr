# SDK v0.1 contract

Status: implemented alpha interface; PX4 integration awaits acceptance. Supported deployment target is Python 3.12 / Ubuntu 24.04. Core code also supports Python 3.9 for local validation; this does not change the target image.

## Coordinates and commands

Metres, seconds, radians. `map` is fixed ENU, centred on the supplied floor map; positive yaw rotates counterclockwise around up. `body` is a relative FLU displacement resolved once, when the command is accepted. All flight commands block until measured arrival or failure. Convex rectangular geofence checks occur in the supervisor after frame conversion. The configured volume refers to the aircraft centre and must be inset from physical walls by aircraft extent plus a validated stopping margin.

| Method | Contract |
| --- | --- |
| `takeoff(z)` | Landed-only; 0.3–1.5 m by default; fresh pose and sufficient battery required |
| `navigate(x,y,z,speed=0.5,frame_id='map')` | Airborne-only; speed must be positive and ≤0.5 m/s; target rejected outside fence |
| `land()` | Cancel active motion and request PX4 landing; wait for landed and disarmed |
| `emergency_stop()` | Latch stop, request controlled landing, return request acknowledgement; never motor kill |
| `get_position()` | Return fresh valid `Position(x,y,z,yaw)` or raise |
| `wait_arrival(timeout=None)` | Wait for the last command; SDK deadline requests landing |
| `set_yaw(yaw)` | Airborne-only yaw goal; arrival includes heading tolerance |
| `set_led(color,effect='solid')` | red/green/blue/white/off; only solid implemented; asynchronous display request |
| `find_marker(id)` | Fresh observed marker in supplied map, not an arbitrary unknown marker pose; raises if absent/stale |
| `photo()` | Save the current downward camera frame on the service and return `Photo(name,width,height,mime,age,position)`; `position` is the pose at that moment or `None` if not valid. Raises `NO_CAMERA_FRAME`, `PHOTO_STALE` (frame older than 1 s) or `PHOTO_CAPACITY` (200 photos / 60 MB per service run) instead of saving an old image. Never used for control. |
| `get_telemetry()` | Return `Telemetry(x,y,z,yaw,battery,armed,landed,state,fresh,valid)` without raising; check `fresh` and `valid` before trusting the position. |
| `navigate_relative(dx=0, dy=0, dz=0, speed=0.5)` | Fly by an offset from the current position. The target is checked by the supervisor like any `navigate` (geofence, speed). |
| `wait(seconds)` | Hover for 0–30 s while the session stays alive; raises `WAIT` outside that range. |
| `wait_for_marker(id, timeout=5)` | Poll `find_marker` until the marker is seen; returns `Marker` or `None` after `timeout` (0–30 s). Other errors are raised. |
| `get_frame()` | Pro level, operator credential: latest downward camera frame as `Frame(data,mime,seq,age,source)`; `Frame.to_array()` decodes to a BGR array with the `vision` extra. Raises `VIDEO_UNAVAILABLE` or `VIDEO_STALE` (older than 1 s) instead of an old picture; not available to browser-sandbox programs. |

Asynchronous flight command handles are not implemented. Photos are stored on the service (`--photo-dir`) and shown to the operator at `GET /photo/<name>`; student programs receive only the description. Context exit requests landing if still airborne. A failed context requests stop; the supervisor's client lease independently expires if communication fails. A new session requires reset after landing; this prevents silent restart.

## Safety implementation boundaries

Single owner, serialized commands, idempotent request IDs within a session, finite-number validation, preflight checks, lease timeout, command deadline, landing latch and mode-loss relinquishment are implemented. Defaults of 0.5 s telemetry age, 2 s lease timeout, 45 s command deadline, 0.12 m arrival radius and 0.5 s arrival dwell are engineering starting values; not flight-validated limits.

Setpoint movement is bounded by requested speed and PX4 gets speed parameters as well. This is not proof that actual speed or stopping distance satisfies the limit: measure the physical trajectory. Yaw slew is delegated to PX4 and needs separate tuning.

The HTTP service binds to loopback only. A random bearer credential is required. The prototype has one trusted operator role, including reset; teacher/student role separation, password storage, approval tied to program hash and OS-level untrusted-code isolation are NOT implemented. Do not expose the service to a school network as-is. DDS access is not authenticated by this credential. Production remote access requires a gateway and isolation of student processes from DDS and hardware devices.

Student programs submitted through `program_start` run in a separate `python -I` process with resource limits, a static AST policy, restricted builtins, an audit hook (no processes, file writes, UDP/DDS or sockets other than the service) and a run-scoped credential limited to flight actions. These layers are defence in depth inside Python. The OS layer is `--sandbox-user` (dedicated account, no supplementary groups, RLIMIT_NPROC; never root) plus image/sandbox/zymyr-sandbox.nft, which confines that account to the service port in the kernel; it must be enabled at deployment and is not yet verified on the Pi. Allowed modules: `zymyr` (`Drone`, `FlightError`, `Position`, `Marker`), `math`, `time`, `random`. Details and limits: docs/STUDENT_PYTHON_VIDEO.ru.md.

The backend currently requires the explicit SITL environment flag. That flag is an operational guard, not a security boundary. Hardware release requires the acceptance gates in the developer handoff included with the source package.

Map pose is computed from camera pixels and published to PX4 external vision; optical flow and range remain PX4 inputs. The first model assumes the fixed simulator camera extrinsic and map/world alignment. Physical calibration, planar-pose ambiguity, observation outliers, covariance and timing need acceptance before hardware use.

## Error codes

`AUTH`, `SESSION`, `BUSY`, `PROGRAM_REJECTED`, `PROGRAM_BUSY`, `PROGRAM_FORBIDDEN`, `PROGRAM_DISABLED`, `VIDEO_UNAVAILABLE`, `VIDEO_STALE`, `INVALID_ARGUMENT`, `GEOFENCE`, `SPEED_LIMIT`, `FRAME`, `POSITION_INVALID`, `STALE_TELEMETRY`, `BATTERY_LOW`, `NOT_FLYING`, `ALREADY_FLYING`, `STOP_LATCHED`, `TIMEOUT`, `CONNECTION`, `MARKER_NOT_FOUND`. During execution, lease loss, geofence breach or loss of control may finish a command with a corresponding failure code. These codes are stable machine-readable values; UI translation belongs in kk/ru/en message catalogues.

## Version and source verification

ROS 2 Jazzy and PX4 1.17 integration follows the official [PX4 ROS 2 guide](https://docs.px4.io/v1.17/en/ros2/user_guide) and [offboard example](https://docs.px4.io/v1.17/en/ros2/offboard_control). The adapter derives versioned DDS topic suffixes from message constants. Source commits are pinned in sim/Dockerfile; the base image digest and apt snapshot remain unpinned and must be frozen after the first successful acceptance build.
