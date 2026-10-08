# vio_mission.py — Overview

`vio_mission.py` is the on-device MQTT bridge that lets the cloud backend
("avilon_server") drive VIO-related missions, mapping, RTK, and indoor-basemap
operations on the RB5 vehicle. It receives JSON commands from the broker,
invokes the corresponding shell scripts / systemd services / file operations
on the device, and publishes JSON acknowledgements plus periodic status
telemetry back to the broker.

## Process model

- Long-running script (started by a systemd unit on the device).
- Single `paho.mqtt.Client` instance authenticated with TLS.
- Two work paths:
  - **Callback path** — `on_message()` dispatches incoming commands by topic.
  - **Main loop** — runs `client.loop_start()` in the background and uses the
    foreground `while True` loop to publish periodic status at 1 Hz and 5 Hz.
- Calibration jobs (`depth_calibration_cmd`, `camera_calibration_cmd`) run for
  minutes, so they never run in the callback: `vio_lib/calibration_jobs.py`
  queues the command to its own thread, acks from there, runs the work in a
  transient systemd unit and publishes status from a 1 Hz status thread.

## Configuration sources

| Path | Purpose |
| --- | --- |
| `/home/avilon/fmu-core/cmd/rb5/config.yaml` | MQTT host / port, `displayserial36` (→ username `avicon<serial>`), `coreserial36` (password), FC serial port, per-broker TLS (`self_sign_certificate`, `self_sign_certificate_path`), optional second broker `mqtt2`. |
| `/home/avilon/multi_vio_v2_ws/services/config/dynamic_env.conf` | `OAK_EEPROM_CALIBRATION=1` enables depth calibration (absent = 0). |
| `/home/avilon/multi_vio_v2_ws/src/avilon_ros_launch/individual_config/<Drone_id>/config/oak_config/camera_setting.sh` | Which OAK SoMs this airframe has (`down_front_camera_id`, `right_left_camera_id`, `up_back_camera_id`) → the calibratable sides. `Drone_id` is `/sys/bus/soc/devices/soc0/serial_number`, as in `get_DroneID.sh`. |
| `/home/avilon/fmc_rpi_scripts/indoor_config/setting.json` | Indoor 2D basemap image path + map config (via `Indoor2DLoader`). |
| `/home/avilon/fmu_map_storage` | RTAB-Map databases and per-map tag/config files (via `MapConfigLoader`). |
| `/home/avilon/indoor_gcs_python/src/avilon_ground_control/scripts/missions` | `.mission` files (via `OnboardFileLoader`). |

## MQTT topics

The username used to scope topics is `avicon<displayserial36>`; `droneSN` is
parsed back out of each incoming topic so responses can be routed.

### Subscribed (incoming `cmd`)

| Topic suffix | Handled `pkg_id` values |
| --- | --- |
| `avilink/fmu_cmd/vio_mission_upload` | `vioUploadMission`, `vioRemoveMission` |
| `avilink/fmu_cmd/vio_mission_select` | `vioSelectMission`, `LoadMissionFromMarker`, `vioTakeoffMission`, `vioReturnHome`, `vioEmergencyLand`, `vioMissionList`, `vioMissionContent` |
| `avilink/fmu_cmd/rtab_map` | `rtabMapList`, `removeMap`, `buildMap`, `stopBuild`, `readMap`, `load_tag`, `save_tag` |
| `avilink/fmu_cmd/fmc_cmd` | `vio_cmd`, `vio_record_cmd`, `imu_calib_cmd`, `update_detect_result`, `camera_cmd`, `rtk_cmd`, `depth_calibration_cmd`, `camera_calibration_cmd` |
| `avilink/fmu_cmd/indoor_basemap` | (any `cmd` → returns the basemap image + config) |

Subscriptions are formed as
`Security/mqtt_server/<username>/avilink/fmu_cmd/<suffix>`.

### Published

- **Responses**: `Security/<droneSN>/mqtt_server/avilink/fmu_cmd/<suffix>` —
  same suffix as the request, payload always includes
  `pkg_type:"res"`, `pkg_id`, `timestamp`, `ack` (1 = success, 0 = error),
  and frequently echoes `device_unique_id` when the request included it.
- **Periodic telemetry** (published from the main loop, scoped to this
  device's username):
  - 1 Hz: `…/fmu_cmd/system_info` — disk free info from
    `GetDiskFreeSpaceInfo("/")` plus `capabilities` (see
    [Calibration capabilities](#calibration-capabilities)).
  - 1 Hz: `…/fmu_cmd/upload_status` — `GetWmsUploadStatus(...)` read from
    `/home/avilon/warehouse_management_backend/status.json`.
  - 5 Hz: `…/fmu_cmd/loading_mission_status` — only published when
    `/tmp/tag_mission_loader_status.json` was updated within the last 2 s.
  - 1 Hz while a job runs, then one final `active:0` packet:
    `…/fmu_cmd/depth_calibration_status` and `…/fmu_cmd/calibration_status`
    (see [Calibration jobs](#calibration-jobs)). Status and `system_info` go to
    every connected broker (`mqtt`, and `mqtt2` when configured).

## Command handlers

### Mission upload / removal (`vio_mission_upload`)

- `vioUploadMission` — converts the backend CSV (`BackEndCsv2MissionCsv`) and
  writes it to `…/missions/<file_name>.mission`. Echoes the file name and
  CSV in the response.
- `vioRemoveMission` — `missionLoader.RemoveFile(file_name)`.

### Mission control (`vio_mission_select`)

- `vioSelectMission` — runs `onboard_send_mission.sh <flightPath>` and returns
  the `.mission` file contents in the response.
- `LoadMissionFromMarker` — starts/stops the `mission_from_tag.service`
  systemd unit based on `action` (`start`/`stop`).
- `vioTakeoffMission` — runs `onboard_send_takeoff.sh`, optionally with
  `--mission <flightPath>`.
- `vioReturnHome` — runs `onboard_send_return_origin.sh`.
- `vioEmergencyLand` — `systemctl start auto_landing`.
- `vioMissionList` — returns `missionLoader.GetListStr()`.
- `vioMissionContent` — returns the raw text of a `.mission` file.

### RTAB-Map (`rtab_map`)

- `rtabMapList` — returns the map list from `MapConfigLoader.GetListStr()`.
- `removeMap` — `MapConfigLoader.RemoveMap(file_name)`.
- `buildMap` — writes `-b <file_name>` into
  `/home/avilon/rtabmap_ws/services/cmd.setting`, then sources
  `start_service.sh`.
- `stopBuild` — sources `stop_service.sh`.
- `readMap` — writes `-r <file_name>` into the same `cmd.setting`, verifies
  the database exists in `MapConfigLoader.GetRtabmapList()`, then sources
  `start_service.sh`. Errors are surfaced via `respJson["error"]`.
- `load_tag` / `save_tag` — read/write tag configs through
  `MapConfigLoader.GetMap` / `SaveMap`. `save_tag` additionally runs
  `/home/avilon/tag_correction_ws/reload_tag_config.sh` to reload the
  in-memory config.

### FMC commands (`fmc_cmd`)

Dispatched by `pkg_id` + `action`:

- `vio_cmd` — writes an argument file
  `/home/avilon/multi_vio_v2_ws/services/odom_argument.app_cmd`
  (`-dl` for non-correction mode, empty otherwise; also forced to `-dl` for
  `VIO_RESTART_NON_CORRECTION`), then runs
  `start_vio_service.sh` / `stop_vio_service.sh` / `restart_vio_service.sh`.
- `vio_record_cmd` — start/stop `bag_debug.service`.
- `imu_calib_cmd` — `IMU_CALIB_START` / `IMU_CALIB_STOP` start/stop
  `imu_calib.service` (ground-only FCU IMU calibration; deliberately not the
  ROS `calibrate_imu_live` verb, which also swaps the bridge).
- `update_detect_result` — start/stop `wms_upload_srv.service`.
- `camera_cmd` — `camera_capture` runs `pub_cam_capture.sh`.
- `rtk_cmd` — writes lat/lon/credentials/caster/port/mount-point (plus
  `server` and `rtkSerial` for base mode) to
  `/home/avilon/fmc_rpi_scripts/rtk_correction/rtk_config`, then orchestrates
  `ntrip_client.service` and `rtk_rover_correction.service`:
  - `RTK_START` — restart ntrip client, stop rover correction.
  - `RTK_STOP` / `RTK_BASE_STOP` — stop both services.
  - `RTK_BASE_START` — stop ntrip client, restart rover correction.
- `depth_calibration_cmd`, `camera_calibration_cmd` — see
  [Calibration jobs](#calibration-jobs).

All of the above except the calibration commands ack `1` once the command has
run, whatever its exit code; an exception (e.g. a missing field) acks `0`.

### Calibration jobs

The wire is the RB3 (`mission_commander_rs`) contract unchanged, so one app
spec serves both drones. One job at a time across both commands. The ack is
immediate on `…/fmu_cmd/fmc_cmd`:

```json
{"pkg_type":"res","pkg_id":"depth_calibration_cmd","action":"CHECK",
 "camera_side":"front","ack":1,"job_id":"dc-1759651200000-1","timestamp":17596512000000}
```

`job_id` is a string; `camera_calibration_cmd` acks also echo `enable` and
`calibration_type`. Refusals are `ack:0` with `error`:

| `error` | when |
| --- | --- |
| `drone is armed` | `run_oak_calibration.sh arm-state` prints `armed` (`unknown` → allowed) |
| `depth calibration in progress` | a depth job is running |
| `calibration session active: <type>/<side>` | a recording runs (same side+type → `ack:1`, idempotent) |
| `depth calibration disabled` | `OAK_EEPROM_CALIBRATION` is not 1, or `oak_dcl_node` is not installed |
| `side not on this airframe` | the side's SoM id is not set in `camera_setting.sh` |
| `stale check, run CHECK again` | APPLY `job_id` is not the last CHECK of that side, or it is older than 10 min |
| `grade is <g>, nothing to apply` | the last CHECK graded anything but `repair` |
| `preview not supported on this drone` | `PREVIEW_START` / `PREVIEW_STOP` (no depth preview on RB5) |
| `no active job`, `job_id does not match the active job`, `cannot cancel while flashing the EEPROM` | CANCEL (the last one also during AUTO's `applying` phase) |

AUTO refuses exactly as CHECK does. A run that loses the wrapper's lock
(`/run/lock/oak_calibration.lock`, exit 75 — e.g. a terminal run or a
`service_manager` flash holds it) is acked `1` and ends with a final
`phase:"error"`, `error:"calibration in progress"`.

**`depth_calibration_cmd`** (`action: CHECK|APPLY|AUTO|CANCEL`, `camera_side`,
`job_id` for APPLY):

- `CHECK` — `systemd-run --unit=depth_calibration_job --collect
  run_oak_calibration.sh dcl <side> calibrate --timeout 120` (calibrate, not check:
  check mode can stop short). The unit's output goes to
  `/tmp/fmc_calibration_jobs/<job_id>_check.log`; its `coverage … %, data … %`
  lines feed the live status and its last `RESULT <path>` line names the
  result JSON. Then `run_oak_calibration.sh restore`. Phases `checking` → `result`
  → `done`. The result and the `…_new_calibration.json` path are kept per side.
- `APPLY` — `run_oak_calibration.sh dcl <side> apply --calibration <new>
  --check-json <check> --yes` in the same transient unit, then `restore`. Final
  packet `applied:true`, `warning:"camera–IMU calibration may need re-verification"`.
- `AUTO` — one button: `run_oak_calibration.sh dcl <side> auto --timeout 120` in
  the same transient unit (watchdog 2 × 120 + 120 s), output in
  `/tmp/fmc_calibration_jobs/<job_id>_auto.log`, then `restore`. The wrapper
  checks; on grade `repair` it flashes the EEPROM once and runs a second DCL
  pass to verify. Its `PHASE checking|applying|verifying` lines drive `phase`;
  `coverage_pct`/`data_pct` are those of the current pass (`applying` keeps the
  check's values, `verifying` starts at `null`). AUTO is an RB5 addition, not
  an RB3 action, and it drops the side's kept CHECK (APPLY after it → `stale
  check`).
- `CANCEL` — `systemctl stop depth_calibration_job`, then `restore`; final
  `phase:"error"`, `error:"cancelled"`. Refused while flashing (APPLY, or AUTO in
  `applying`); allowed in AUTO's `checking` / `verifying`. A cancel in
  `verifying` comes after the flash, so that final packet still carries
  `applied:true` and the `warning`.

`…/fmu_cmd/depth_calibration_status`:

```json
{"active":1,"job_id":"dc-1759651200000-1","camera_side":"front","phase":"checking",
 "elapsed_s":12,"coverage_pct":45.0,"data_pct":63.6,"applied":false}
```

The final `active:0` packet carries `result` (`grade`, `rotation_change_deg`,
`rotation_deg`, `sampson_current_px`, `sampson_achievable_px`,
`depth_error_pct`) and `job_id` after a CHECK, and `warning`/`error` when set.

AUTO runs `phase` `checking` → (`applying` → `verifying` on grade `repair`) →
`done`, or `error`. Its `done` packet adds `outcome` and `verify`; `result` is
the first pass, `verify` the second pass (same keys, plus `coverage_pct` /
`data_pct`) or `null`:

| `outcome` | EEPROM | `applied` | `verify` |
| --- | --- | --- | --- |
| `ok` | untouched, nothing to repair | false | `null` |
| `factory` | untouched, still factory calibration | false | `null` |
| `insufficient` | untouched; retry with more motion / texture | false | `null` |
| `apply_failed` | flash refused or failed (`error` says why) | false | `null` |
| `repaired` | flashed, second pass graded `ok` | true | object |
| `repaired_unverified` | flashed, second pass not `ok` (never re-flashed) | true | object |

```json
{"active":1,"job_id":"dc-1759910400000-2","camera_side":"front","phase":"verifying",
 "elapsed_s":151,"coverage_pct":30.0,"data_pct":40.0,"applied":false}
{"active":0,"job_id":"dc-1759910400000-2","camera_side":"front","phase":"done",
 "elapsed_s":274,"coverage_pct":88.1,"data_pct":97.5,"applied":true,
 "outcome":"repaired",
 "result":{"grade":"repair","rotation_change_deg":[0.039,0.979,0.003],"rotation_deg":0.9798,
           "sampson_current_px":1.086,"sampson_achievable_px":0.283,
           "depth_error_pct":{"1":1.0,"2":2.0,"5":5.0,"10":10.0},"coverage_pct":90.6,"data_pct":100.0},
 "verify":{"grade":"ok","rotation_change_deg":[0.001,0.004,0.0],"rotation_deg":0.0041,
           "sampson_current_px":0.29,"sampson_achievable_px":0.28,
           "depth_error_pct":{"1":0.2,"2":0.4,"5":1.0,"10":2.0},"coverage_pct":88.1,"data_pct":97.5},
 "warning":"camera–IMU calibration may need re-verification"}
```

`applied` stays `false` in the `active:1` packets; only the final packet says
whether the EEPROM was written.

**`camera_calibration_cmd`** (`action: CAMERA_CALIBRATION`, `camera_side`,
`enable: 1|0`, `calibration_type: static|dynamic`, default dynamic):

- `enable:1` — `systemd-run --unit=calibration_session --collect
  record_calibration_session.sh <side> <type>`; the script stops VIO, records
  the bag under `Runtime_Log/calibration_bags/` and restores the OAK units on
  exit.
- `enable:0` — `systemctl --no-block stop calibration_session` (waits up to
  15 s for the script's cleanup); `ack:1` even when nothing runs.

`…/fmu_cmd/calibration_status` while active:

```json
{"active":1,"camera_side":"front","calibration_type":"static",
 "recording":{"file":"front_static_20261005_120000.bag","bytes":52428800,"duration_s":12},
 "services":{"session":"active","capture":null},
 "progress":{"mode":"static","side":"front","frames":120,"tags":null,"coverage_pct":null,
             "complete":0,"motion":null,"ended":0,"bag":"…","bytes":52428800,"duration_s":12.4},
 "preview_track":null}
```

`progress` is `/tmp/calibration_session_status.json` minus `ts`, `null` when
older than 3 s or from an earlier session. The final `active:0` packet carries
`recording`, the last `progress` and `end_reason`: `stopped` (after
`enable:0`) or `error` (the unit ended by itself or could not start). RB5 never
reports `complete`.

VIO stays down after every job; the app restarts it with `vio_cmd`.

### Calibration capabilities

`system_info.capabilities` (re-read at most every 5 s):

```json
{"calibration_record":1,"depth_preview":0,"depth_calibration":1,
 "rectification_source":"eeprom","sides":["front","down","left","right"]}
```

- `depth_calibration: 1` only when `OAK_EEPROM_CALIBRATION=1` **and**
  `install/lib/oak_cams/oak_dcl_node` exists; otherwise the key is absent.
- `rectification_source` aggregates the `AD`/`BC` values of every
  `/tmp/oak_rectification_<mxid>.json`, ignoring `off` pairs: all `eeprom` →
  `eeprom`, all `mesh_file` → `mesh_file`, both → `mixed`; absent when no OAK
  node has reported.
- `sides` — sides whose SoM id is set in `camera_setting.sh`
  (`down_front_camera_id` → down, front; `right_left_camera_id` → right, left;
  `up_back_camera_id` → up, back).

### Indoor basemap (`indoor_basemap`)

For any `pkg_type == 'cmd'`: reads the configured basemap image,
base64-encodes it, and publishes it together with `map_config` from
`Indoor2DLoader`. If the indoor configuration is missing or invalid the
command is silently ignored (no response sent).

## Response envelope

All command handlers respond with a JSON object of this shape (extra fields
per command):

```json
{
  "pkg_type": "res",
  "pkg_id": "<same as request>",
  "timestamp": <UTC microsecond-ish int>,
  "ack": 0 | 1,
  "error": "<present on failure>",
  "device_unique_id": "<echoed when provided>"
}
```

`timestamp` is produced by `get_utc_time()` as
`int(now_utc.timestamp() * 10000)` (i.e. 100 µs ticks).

## External dependencies

- Python packages: `paho-mqtt`, `pyyaml`, `pytz`, `crcmod`, `pyserial`,
  `numpy`. Also imports the in-repo modules `avilink`, `base`,
  `configuration`, and the `vio_lib` package (`BackEndCsv2MissionCsv`,
  `Indoor2DLoader`, `OnboardFileLoader`, `MapConfigLoader`,
  `GetTagMissionLoaderStatus`, `GetDiskFreeSpaceInfo`, `GetCapabilities`,
  `GetWmsUploadStatus`, `CalibrationJobs`).
- Shell scripts and systemd units under `/home/avilon/indoor_gcs_python`,
  `/home/avilon/multi_vio_v2_ws`, `/home/avilon/rtabmap_ws`, and
  `/home/avilon/tag_correction_ws`. These are not part of this repo and must
  be present on the target device.

## Operational notes

- This script is intended to run **on the RB5 device**, not on a host
  development machine — most of the paths it reads/writes (`/home/avilon/
  fmu-core/...`, `/home/avilon/multi_vio_v2_ws/...`, the mission directory)
  only exist on-target.
- Several handlers shell out via `os.system("source …/start_service.sh")`,
  so the user that runs `vio_mission.py` must have permission to start the
  referenced systemd services (typically via passwordless `sudo` or by
  running as root).
- The calibration state machine has host tests: `python3 -m pytest tests`
  (no device, systemd or broker needed). Keep `vio_lib/calibration_jobs.py`
  Python 3.6-compatible — the RB5 runs Ubuntu 18.04.
- Errors inside `on_message` are caught and converted into `ack: 0`
  responses; the main loop, however, has no top-level error handler — an
  unhandled exception there will terminate the process and rely on systemd
  to restart it.
