#!/bin/sh
# launch_snr.sh — start snr_broadcast.js on the LR405, fully detached.
#
# Lives on the LR405 at /data/misc/avilon/nodejs_405uart/launch_snr.sh
# Pushed by deploy.sh from the RB5.
#
# Manual debug on the device:
#   /data/misc/avilon/nodejs_405uart/launch_snr.sh
#   cat /tmp/launch_snr.log     # what this script did
#   cat /tmp/snr_broadcast.log  # what node printed
#
# This script always exits 0 (so deploy.sh's ssh call succeeds even on partial
# failure). Real success/failure is determined by deploy.sh's verify step.

NODE_DIR=/data/misc/avilon/nodejs_405uart
APP=snr_broadcast.js
APP_LOG=/tmp/snr_broadcast.log
LAUNCH_LOG=/tmp/launch_snr.log

ts() { date '+%Y-%m-%d %H:%M:%S'; }

{
    echo "=========================================="
    echo "[$(ts)] launch_snr.sh starting"
    echo "uname:   $(uname -a)"
    echo "shell:   $0  (pid $$)"
    echo "node:    $(ls -la "$NODE_DIR/node" 2>&1)"
    echo "app js:  $(ls -la "$NODE_DIR/$APP" 2>&1)"

    echo "[$(ts)] pre-launch pgrep:"
    pgrep -af "$APP" || echo "  (no existing $APP process)"

    echo "[$(ts)] pkill -f $APP"
    pkill -f "$APP"
    PKILL_RC=$?
    echo "  pkill rc=$PKILL_RC"
    sleep 1

    echo "[$(ts)] checking bind addr 192.168.225.1:"
    ip addr 2>/dev/null | grep -w 192.168.225.1 \
        || ifconfig 2>/dev/null | grep -w 192.168.225.1 \
        || echo "  WARNING: 192.168.225.1 not on any interface — node will EADDRNOTAVAIL"

    echo "[$(ts)] starting $APP (detached: subshell + trap HUP)"
    # Subshell + ignore-SIGHUP = same trick `nohup` uses, works on any POSIX sh.
    # Stdio redirected so the SSH session can disconnect immediately.
    ( trap '' HUP; "$NODE_DIR/node" "$NODE_DIR/$APP" </dev/null >"$APP_LOG" 2>&1 & )

    sleep 2
    echo "[$(ts)] post-launch pgrep:"
    pgrep -af "$APP" || echo "  FAIL: $APP not running"

    echo "[$(ts)] post-launch netstat :8586:"
    netstat -lnt 2>/dev/null | grep 8586 || echo "  FAIL: port 8586 not bound"

    echo "[$(ts)] post-launch tail of $APP_LOG:"
    tail -n 20 "$APP_LOG" 2>/dev/null || echo "  (no $APP_LOG)"

    echo "[$(ts)] launch_snr.sh done"
} >> "$LAUNCH_LOG" 2>&1

echo __LAUNCH_OK__
exit 0
