# lr405-sap-deploy

Deploy SNR broadcaster + SAP bring-up script to the LR405 (SAP role).

## Files

- `snr_broadcast.js` — Runs on LR405. Once per second it checks whether `ath0` exists (AP up), then parses `wlanconfig ath0 list` via `awk` to extract per-station `mac`, `rssi`, `snr`, `txrate`, `channel`. Each tick emits one CSV row per associated station (or a single status row when no STA is associated / AP is down).
  - **TCP server**: listens on `192.168.225.1:8586`. On connect, sends the CSV header then streams one row per second. Only one client at a time — a new connection replaces the previous socket.
  - **Log file**: appends every emitted row to `/data/misc/avilon/nodejs_405uart/snr_log.csv` (header written on first run if the file does not exist).
  - **Schema**: `timestamp,conn_type,mac,rssi,snr,txrate,channel`
    - `timestamp` — `YYYY-MM-DD HH:MM:SS` (UTC, from `toISOString()`)
    - `conn_type` — `0` = AP not up (no `ath0`), `1` = AP up / no STA associated, `2` = STA associated (data fields populated)
    - `mac`/`rssi`/`snr`/`txrate`/`channel` — empty when `conn_type` < 2
  - Downstream (RB5) prepends `host_timestamp` and appends GPS fields when re-logging.
- `start_sap2` — `/etc/wlan/start_sap2` replacement. Loads QCA wifi modules, brings up `ath0` as an AP, starts `hostapd_w`, pins IRQ affinity, and launches the avilon node services (`udp_serial_server_dual.js`, `rssi_broadcast.js`, `snr_broadcast.js`).
- `deploy.sh` — Pushes the two files to the LR405 over SSH/SCP and restarts `snr_broadcast.js`.

## Usage

Run on the RB5 (host can reach `192.168.225.1`):

```
cd /home/avilon/fmc_rpi_scripts/lr405-sap-deploy
./deploy.sh
```

Target: `root@192.168.225.1` (password hardcoded to `avilon`). Non-interactive — `deploy.sh` auto-answers the SSH password prompt via a `python3` pty helper.

## What deploy.sh does

1. `scp snr_broadcast.js` → `/data/misc/avilon/nodejs_405uart/`
2. `scp start_sap2` → `/etc/wlan/start_sap2`
3. `chmod +x /etc/wlan/start_sap2 && sync`
4. `pkill -f snr_broadcast.js` and relaunch with the bundled `node` binary

`start_sap2` is **not** restarted by `deploy.sh` — it only takes effect on the next SAP bring-up / reboot.
