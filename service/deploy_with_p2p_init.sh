#Wrapper script;Update service entry point.

# Use BASH_SOURCE[0] instead of $0 because the update service runs this script
# via 'source', which makes $0 resolve to /bin/bash instead of the script path.
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "$SCRIPT_DIR/.."

# The deployment shape, from the update bundle's manifest. The update service
# exports every install.env entry into this script's environment
# (update-service/internal/system/system.go), which is the only channel a
# script it runs unattended has. Each variable is one answer of fmu_init.py's
# deployment menu, and none has a default: a guessed shape is how a bundle
# meant to be p2p-only left mqtt2 running (an fmu-core bundle ships its own
# config.yaml with mqtt2 enabled, and the old flag path never turned it off).
#
#   AVILON_MODE         p2p | external | dual        menu mode 1 / 2 / 3
#   AVILON_SERVER       external server profile      external only
#   AVILON_SERVER2      external server profile      dual only (mqtt2)
#   AVILON_RSSI         p2p | wifi | wwan            external, dual (p2p mode: p2p)
#   AVILON_DUAL_CAMERA  on | off                     dual only
#
# p2p and external disable an mqtt2 already in config.yaml (host kept) and
# write enableHost2: false. A variable the mode does not use must be empty or
# absent -- set, it contradicts the mode and fails the update. A missing or
# contradicting answer fails here, before anything is written, and the update
# service rolls the tree back. Profiles are config_templates/servers/*.yaml.
fail() {
    echo "[p2p] ERROR: $*"
    echo "[p2p] manifest install.env must set the deployment shape; nothing was written"
    return 1
}
need() { [ -n "${!1}" ] || { fail "AVILON_MODE=$AVILON_MODE needs $1"; return 1; }; }
unset_for_mode() { [ -z "${!1}" ] || { fail "AVILON_MODE=$AVILON_MODE does not use $1 (got '${!1}'); leave it empty"; return 1; }; }

case "$AVILON_MODE" in
    p2p)
        unset_for_mode AVILON_SERVER && unset_for_mode AVILON_SERVER2 \
            && unset_for_mode AVILON_DUAL_CAMERA || return 1 2>/dev/null || exit 1
        if [ -n "$AVILON_RSSI" ] && [ "$AVILON_RSSI" != p2p ]; then
            fail "AVILON_MODE=p2p shows the p2p link's RSSI; AVILON_RSSI must be p2p or empty"
            return 1 2>/dev/null || exit 1
        fi
        init_args=(--mode p2p) ;;
    external)
        need AVILON_SERVER && need AVILON_RSSI && unset_for_mode AVILON_SERVER2 \
            && unset_for_mode AVILON_DUAL_CAMERA || return 1 2>/dev/null || exit 1
        init_args=(--mode external -s "$AVILON_SERVER" -i "$AVILON_RSSI") ;;
    dual)
        need AVILON_SERVER2 && need AVILON_RSSI && need AVILON_DUAL_CAMERA \
            && unset_for_mode AVILON_SERVER || return 1 2>/dev/null || exit 1
        init_args=(--mode dual -2 "$AVILON_SERVER2" -i "$AVILON_RSSI" --dual-camera "$AVILON_DUAL_CAMERA") ;;
    *)
        fail "AVILON_MODE must be p2p, external or dual (got '${AVILON_MODE}')"
        return 1 2>/dev/null || exit 1 ;;
esac

# AVILON_ADAT=on installs and enables drone_api.service (ADAT / Orin bridge);
# anything else leaves it stopped and disabled. Read by service/deploy.sh.
export AVILON_ADAT="${AVILON_ADAT:-off}"

# AVILON_MYSQL_ROOT_PW (or AVILON_MYSQL_ROOT_PW_<HOST>) is read from the
# environment by fmu_init.py itself and deliberately not passed as an argument:
# an argument would show up in `ps` for every process on the unit.
echo "[p2p] fmu_init.py ${init_args[*]}"
.pyenv/bin/python fmu_init.py "${init_args[@]}"
init_status=$?
if [ "$init_status" -eq 2 ]; then
    # 2 is a rejected command line -- the manifest's answers contradict each
    # other or name no such profile. fmu_init.py exits before writing anything,
    # so failing here costs nothing and stops a misconfigured bundle landing.
    fail "fmu_init.py rejected ${init_args[*]} -- see the lines above"
    return 1 2>/dev/null || exit 1
elif [ "$init_status" -ne 0 ]; then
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
