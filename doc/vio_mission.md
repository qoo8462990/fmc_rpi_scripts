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

## Configuration sources

| Path | Purpose |
| --- | --- |
| `/home/avilon/fmu-core/cmd/rb5/config.yaml` | MQTT host / port, `displayserial36` (→ username `avicon<serial>`), `coreserial36` (password), FC serial port. |
| `/home/avilon/fmc_rpi_scripts/config.ini` | `[server] certificates` path used for `client.tls_set`. |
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
| `avilink/fmu_cmd/fmc_cmd` | `vio_cmd`, `vio_record_cmd`, `update_detect_result`, `camera_cmd`, `rtk_cmd` |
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
    `GetDiskFreeSpaceInfo("/")`.
  - 1 Hz: `…/fmu_cmd/upload_status` — `GetWmsUploadStatus(...)` read from
    `/home/avilon/warehouse_management_backend/status.json`.
  - 5 Hz: `…/fmu_cmd/loading_mission_status` — only published when
    `/tmp/tag_mission_loader_status.json` was updated within the last 2 s.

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
- `update_detect_result` — start/stop `wms_upload_srv.service`.
- `camera_cmd` — `camera_capture` runs `pub_cam_capture.sh`.
- `rtk_cmd` — writes lat/lon/credentials/caster/port/mount-point (plus
  `server` and `rtkSerial` for base mode) to
  `/home/avilon/fmc_rpi_scripts/rtk_correction/rtk_config`, then orchestrates
  `ntrip_client.service` and `rtk_rover_correction.service`:
  - `RTK_START` — restart ntrip client, stop rover correction.
  - `RTK_STOP` / `RTK_BASE_STOP` — stop both services.
  - `RTK_BASE_START` — stop ntrip client, restart rover correction.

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
  `GetTagMissionLoaderStatus`, `GetDiskFreeSpaceInfo`, `GetWmsUploadStatus`).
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
- Errors inside `on_message` are caught and converted into `ack: 0`
  responses; the main loop, however, has no top-level error handler — an
  unhandled exception there will terminate the process and rely on systemd
  to restart it.
