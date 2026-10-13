#Wrapper script;Update service entry point.

# Use BASH_SOURCE[0] instead of $0 because the update service runs this script
# via 'source', which makes $0 resolve to /bin/bash instead of the script path.
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "$SCRIPT_DIR/.."

# The deployment shape, from the update bundle's manifest. The update service
# exports every install.env entry into this script's environment
# (update-service/internal/system/system.go), which is the only channel a
# script it runs unattended has. The defaults below are menu answers
# 3 / tw2 / p2p / disabled written as variables -- p2p primary with tw2 as
# mqtt2, RSSI read off the p2p link, video kept on-aircraft -- so a manifest
# that says nothing still provisions the dual-telemetry shape.
#
# Set AVILON_SERVER2= (empty) to get the old p2p-only behaviour back: no mqtt2,
# nothing registered, no password needed. --dual-camera is still passed then,
# so the default "off" writes enableHost2: false into the camera-app configs
# (host2 line kept) -- a unit provisioned dual earlier would otherwise keep
# streaming to a host2 the manifest just dropped. "on" without AVILON_SERVER2
# is a manifest error that fmu_init.py rejects before writing anything.
AVILON_RSSI="${AVILON_RSSI:-p2p}"
AVILON_SERVER2="${AVILON_SERVER2-tw2}"
AVILON_DUAL_CAMERA="${AVILON_DUAL_CAMERA:-off}"
# AVILON_ADAT=on installs and enables drone_api.service (ADAT / Orin bridge);
# anything else leaves it stopped and disabled. Read by service/deploy.sh.
export AVILON_ADAT="${AVILON_ADAT:-off}"

init_args=(-i "$AVILON_RSSI")
if [ -n "$AVILON_SERVER" ]; then
    init_args+=(-s "$AVILON_SERVER")
fi
if [ -n "$AVILON_SERVER2" ]; then
    init_args+=(-2 "$AVILON_SERVER2")
fi
init_args+=(--dual-camera "$AVILON_DUAL_CAMERA")

# AVILON_MYSQL_ROOT_PW (or AVILON_MYSQL_ROOT_PW_<HOST>) is read from the
# environment by fmu_init.py itself and deliberately not passed as an argument:
# an argument would show up in `ps` for every process on the unit.
echo "[p2p] fmu_init.py ${init_args[*]}"
.pyenv/bin/python fmu_init.py "${init_args[@]}"
init_status=$?
if [ "$init_status" -ne 0 ]; then
    # Not fatal here on purpose: aborting would fail the update and roll the
    # whole tree back, when one re-run of fmu_init.py fixes the unit. But a
    # non-zero exit does not mean only registration failed -- an exception
    # anywhere stops the script where it is, and config.ini, the camera configs
    # and fmu-core's config.yaml are written in that order before registration.
    # A per-host registration failure is reported by name; a traceback means
    # everything after it was skipped.
    echo "[p2p] WARNING: fmu_init.py exited $init_status -- see the lines above."
    echo "[p2p] a traceback above means config was left partly written; re-run fmu_init.py ${init_args[*]}"
fi

service/deploy.sh


# ignore until new version check
# echo "[p2p] deploy lr405-sap (broadcaster on LR405 :8586)..."
# bash "$SCRIPT_DIR/../lr405-sap-deploy/deploy.sh" \
#     || { echo "[p2p] lr405-sap deploy FAILED — aborting p2p deploy"; return 1 2>/dev/null || exit 1; }

# echo "[p2p] deploy lr_wifi_logger (RB5-side consumer)..."
# sudo bash "$SCRIPT_DIR/../lr_wifi_logger/deploy.sh" \
#     || { echo "[p2p] lr_wifi_logger deploy FAILED — aborting p2p deploy"; return 1 2>/dev/null || exit 1; }
