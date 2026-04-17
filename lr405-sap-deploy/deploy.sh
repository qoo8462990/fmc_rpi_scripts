#!/bin/bash
set -euo pipefail

# deploy.sh — Deploy snr_broadcast.js + start_sap2 to LR405 (SAP)
#
# Run this ON THE RB5 from /home/avilon/fmc_rpi_scripts/lr405-sap-deploy/
#
# Usage:
#   ./deploy.sh           # deploy + verify
#   ./deploy.sh --debug   # also dump remote log on success
#
# Fully non-interactive. LR405 password is hardcoded (avilon).
# Idempotent — safe to re-run on fresh devices and on devices already running.

# Re-exec under bash if invoked via `sh deploy.sh` (we use bash features).
if [ -z "${BASH_VERSION:-}" ]; then
    exec bash "$0" "$@"
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SAP_HOST="192.168.225.1"
SAP_USER="root"
SAP_PASS="avilon"
SAP_NODE_DIR="/data/misc/avilon/nodejs_405uart"
SAP_PORT=8586
REMOTE_LOG="/tmp/snr_broadcast.log"        # node stdout/stderr
REMOTE_LAUNCH_LOG="/tmp/launch_snr.log"    # launch_snr.sh's own diagnostics

SSH_OPTS="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=5"

DEBUG=0
[[ "${1:-}" == "--debug" ]] && DEBUG=1

# ---- output helpers --------------------------------------------------------
if [ -t 1 ]; then
    C_INFO=$'\033[1;36m'; C_OK=$'\033[1;32m'; C_WARN=$'\033[1;33m'
    C_ERR=$'\033[1;31m'; C_OFF=$'\033[0m'
else
    C_INFO=""; C_OK=""; C_WARN=""; C_ERR=""; C_OFF=""
fi
log()  { printf "%s[deploy]%s %s\n" "$C_INFO" "$C_OFF" "$*"; }
ok()   { printf "%s[ ok  ]%s %s\n"  "$C_OK"   "$C_OFF" "$*"; }
warn() { printf "%s[warn ]%s %s\n"  "$C_WARN" "$C_OFF" "$*"; }
err()  { printf "%s[FAIL ]%s %s\n"  "$C_ERR"  "$C_OFF" "$*" >&2; }
die()  { err "$*"; exit 1; }

# ---- auto_ssh: ssh/scp with auto password injection ------------------------
auto_ssh() {
    python3 << 'PYEOF' - "$@"
import pty, os, sys, select

cmd = sys.argv[1:]
pid, fd = pty.fork()
if pid == 0:
    os.execvp(cmd[0], cmd)
else:
    password_sent = False
    while True:
        try:
            r, _, _ = select.select([fd], [], [], 30)
        except Exception:
            break
        if not r:
            break
        try:
            data = os.read(fd, 4096)
        except OSError:
            break
        if not data:
            break
        text = data.decode("utf-8", errors="replace")
        if "assword" in text and not password_sent:
            os.write(fd, (os.environ["_SAP_PASS"] + "\n").encode())
            password_sent = True
        else:
            sys.stdout.write(text)
            sys.stdout.flush()
    _, status = os.waitpid(pid, 0)
    sys.exit(os.WEXITSTATUS(status))
PYEOF
}

# remote — run a command on the LR405; stdout from the remote is returned.
remote() {
    auto_ssh ssh ${SSH_OPTS} "${SAP_USER}@${SAP_HOST}" "$@"
}

# remote_quiet — same as remote, but discard remote stdout (still propagates exit).
remote_quiet() {
    remote "$@" >/dev/null
}

export _SAP_PASS="${SAP_PASS}"
trap 'unset _SAP_PASS' EXIT

# ---- pre-flight ------------------------------------------------------------
log "target: ${SAP_USER}@${SAP_HOST}  (node dir: ${SAP_NODE_DIR})"

if ! ping -c1 -W2 "${SAP_HOST}" >/dev/null 2>&1; then
    die "host ${SAP_HOST} is unreachable (ping failed) — check Wi-Fi link / cabling"
fi
ok "host reachable"

# Probe that ssh+password actually works before any file ops.
if ! remote_quiet "true"; then
    die "ssh login to ${SAP_USER}@${SAP_HOST} failed (wrong password? sshd down?)"
fi
ok "ssh auth ok"

# Verify required remote paths exist (fresh device sanity check).
if ! remote_quiet "[ -x ${SAP_NODE_DIR}/node ]"; then
    die "${SAP_NODE_DIR}/node not found or not executable on LR405 — node runtime missing"
fi
if ! remote_quiet "[ -d /etc/wlan ]"; then
    die "/etc/wlan does not exist on LR405 — wrong target image?"
fi
ok "remote paths ok"

# ---- step 1: copy snr_broadcast.js -----------------------------------------
log "[1/5] copy snr_broadcast.js → ${SAP_NODE_DIR}/"
if ! auto_ssh scp ${SSH_OPTS} "${SCRIPT_DIR}/snr_broadcast.js" \
        "${SAP_USER}@${SAP_HOST}:${SAP_NODE_DIR}/snr_broadcast.js"; then
    die "scp snr_broadcast.js failed"
fi
ok "snr_broadcast.js copied"

# ---- step 2: copy start_sap2 -----------------------------------------------
log "[2/5] copy start_sap2 → /etc/wlan/"
if ! auto_ssh scp ${SSH_OPTS} "${SCRIPT_DIR}/start_sap2" \
        "${SAP_USER}@${SAP_HOST}:/etc/wlan/start_sap2"; then
    die "scp start_sap2 failed"
fi
ok "start_sap2 copied"

# ---- step 3: chmod + sync --------------------------------------------------
log "[3/5] chmod +x start_sap2 + sync"
if ! remote_quiet "chmod +x /etc/wlan/start_sap2 && sync"; then
    die "remote chmod/sync failed"
fi
ok "perms set"

# ---- step 4: push launch_snr.sh + invoke it --------------------------------
# All launch logic lives in launch_snr.sh on the device. It writes its own
# diagnostics to ${REMOTE_LAUNCH_LOG} so you can ssh in and read the log
# even if this deploy step fails. The launch script always echoes
# __LAUNCH_OK__ and exits 0 — verify in step 5 decides real success.
log "[4/5] push launch_snr.sh + invoke"
if ! auto_ssh scp ${SSH_OPTS} "${SCRIPT_DIR}/launch_snr.sh" \
        "${SAP_USER}@${SAP_HOST}:${SAP_NODE_DIR}/launch_snr.sh"; then
    die "scp launch_snr.sh failed"
fi
if ! remote_quiet "chmod +x ${SAP_NODE_DIR}/launch_snr.sh"; then
    die "chmod launch_snr.sh failed"
fi

LAUNCH_RC=0
LAUNCH_OUT="$(remote "${SAP_NODE_DIR}/launch_snr.sh" 2>&1)" || LAUNCH_RC=$?
if [ $LAUNCH_RC -ne 0 ] || ! printf '%s' "$LAUNCH_OUT" | grep -q __LAUNCH_OK__; then
    err "launch_snr.sh did not return __LAUNCH_OK__ (ssh rc=${LAUNCH_RC})"
    err "ssh output:"
    printf '%s\n' "$LAUNCH_OUT" >&2
    err ""
    err "remote launch log (${REMOTE_LAUNCH_LOG}):"
    remote "tail -n 60 ${REMOTE_LAUNCH_LOG} 2>/dev/null || echo '(no log)'" >&2 || true
    exit 1
fi
ok "launch_snr.sh executed"

# ---- step 5: verify --------------------------------------------------------
log "[5/5] verify (waiting 3s for bind)..."
sleep 3

# Single round trip: report pid, port state, and last lines of remote log.
VERIFY_CMD="\
PID=\$(pgrep -f snr_broadcast.js | head -1); \
PORT_OK=no; netstat -lnt 2>/dev/null | grep -q ':${SAP_PORT} ' && PORT_OK=yes; \
echo \"PID=\${PID:-none}\"; \
echo \"PORT_${SAP_PORT}=\${PORT_OK}\"; \
echo '--- remote log tail ---'; \
tail -n 20 ${REMOTE_LOG} 2>/dev/null || echo '(no log file)';"

# tr -d '\r' — auto_ssh runs ssh under a local pty which converts \n→\r\n;
# without stripping, lines end in \r and pattern matches like *"=yes" fail.
VERIFY_OUT="$(remote "${VERIFY_CMD}" | tr -d '\r')" || die "verification ssh failed"

PID_LINE=$(echo "$VERIFY_OUT"   | grep -E '^PID='        | head -1 || true)
PORT_LINE=$(echo "$VERIFY_OUT"  | grep -E '^PORT_'       | head -1 || true)

if [[ "$PID_LINE" == "PID=none" ]] || [[ "$PORT_LINE" != *"=yes" ]]; then
    err "snr_broadcast.js did NOT come up cleanly"
    err "  ${PID_LINE}"
    err "  ${PORT_LINE}"
    err "node app log (${REMOTE_LOG}):"
    echo "$VERIFY_OUT" | sed -n '/--- remote log tail ---/,$p' >&2
    err ""
    err "launch script log (${REMOTE_LAUNCH_LOG}):"
    remote "tail -n 60 ${REMOTE_LAUNCH_LOG} 2>/dev/null || echo '(no log)'" >&2 || true
    err ""
    err "Manual repro on the LR405:"
    err "  ssh ${SAP_USER}@${SAP_HOST}"
    err "  ${SAP_NODE_DIR}/launch_snr.sh    # re-run launcher (writes ${REMOTE_LAUNCH_LOG})"
    err "  cat ${REMOTE_LAUNCH_LOG}         # see what launcher did"
    err "  cat ${REMOTE_LOG}                # see what node printed"
    err "  cd ${SAP_NODE_DIR} && ./node snr_broadcast.js   # foreground run"
    exit 1
fi

ok "snr_broadcast.js running (${PID_LINE}, ${PORT_LINE})"
if [[ $DEBUG -eq 1 ]]; then
    log "remote log tail:"
    echo "$VERIFY_OUT" | sed -n '/--- remote log tail ---/,$p'
fi

log "deploy complete — RB5 lr-wifi-logger should reconnect within ~5s"
