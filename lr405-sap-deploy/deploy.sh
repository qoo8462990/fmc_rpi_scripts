#!/bin/bash
set -euo pipefail

# deploy.sh — Deploy snr_broadcast.js + start_sap2 to LR405 (SAP)
#
# Run this ON THE RB5 from /home/avilon/fmc_rpi_scripts/lr405-sap-deploy/
#
# Usage:
#   ./deploy.sh
#
# Fully non-interactive. LR405 password is hardcoded (avilon).

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SAP_HOST="192.168.225.1"
SAP_USER="root"
SAP_PASS="avilon"
SAP_NODE_DIR="/data/misc/avilon/nodejs_405uart"

SSH_OPTS="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR"

echo "=== SAP deploy to ${SAP_USER}@${SAP_HOST} ==="

# Helper: run a command with auto password via python3 pty
auto_ssh() {
    python3 << 'PYEOF' - "$@"
import pty, os, sys, select

args = sys.argv[1:]
cmd = args

pid, fd = pty.fork()
if pid == 0:
    os.execvp(cmd[0], cmd)
else:
    password_sent = False
    while True:
        try:
            r, _, _ = select.select([fd], [], [], 30)
        except:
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

export _SAP_PASS="${SAP_PASS}"

echo "[1/6] Copying snr_broadcast.js → ${SAP_NODE_DIR}/"
auto_ssh scp ${SSH_OPTS} "${SCRIPT_DIR}/snr_broadcast.js" "${SAP_USER}@${SAP_HOST}:${SAP_NODE_DIR}/snr_broadcast.js"

echo "[2/6] Copying start_sap2 → /etc/wlan/"
auto_ssh scp ${SSH_OPTS} "${SCRIPT_DIR}/start_sap2" "${SAP_USER}@${SAP_HOST}:/etc/wlan/start_sap2"

echo "[3/6] Copying record_dmesg.sh → /data/dmesg_logger/"
auto_ssh ssh ${SSH_OPTS} "${SAP_USER}@${SAP_HOST}" "mkdir -p /data/dmesg_logger"
auto_ssh scp ${SSH_OPTS} "${SCRIPT_DIR}/record_dmesg.sh" "${SAP_USER}@${SAP_HOST}:/data/dmesg_logger/record_dmesg.sh"

echo "[4/6] Syncing filesystem on LR405..."
auto_ssh ssh ${SSH_OPTS} "${SAP_USER}@${SAP_HOST}" "chmod +x /etc/wlan/start_sap2 /data/dmesg_logger/record_dmesg.sh && sync"

echo "[5/6] Restarting snr_broadcast.js on SAP..."
auto_ssh ssh ${SSH_OPTS} "${SAP_USER}@${SAP_HOST}" "pkill -f snr_broadcast.js 2>/dev/null; sleep 1; ${SAP_NODE_DIR}/node ${SAP_NODE_DIR}/snr_broadcast.js &"

echo "[6/6] Starting dmesg logger if not already running..."
auto_ssh ssh ${SSH_OPTS} "${SAP_USER}@${SAP_HOST}" "pgrep -f record_dmesg.sh >/dev/null || /data/dmesg_logger/record_dmesg.sh &"

unset _SAP_PASS

echo ""
echo "=== SAP deploy complete ==="
