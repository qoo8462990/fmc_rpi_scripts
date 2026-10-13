#!/bin/bash
# Bound /var/log/syslog (and the other rsyslog files) by size.
#
# 1. Add "maxsize 100M" to every block of /etc/logrotate.d/rsyslog that has a
#    "rotate N" line. logrotate then rotates a file as soon as it is over 100M,
#    even before its daily/weekly interval; the existing rotate counts (7 / 4)
#    and compression stay as shipped by Ubuntu.
# 2. Install and enable logrotate-hourly.timer so the size check actually runs
#    every hour instead of once a day at 06:25.
#
# Idempotent: re-running it changes nothing once both are in place.
# Called from deploy.sh; can also be run on its own: sudo bash deploy_logrotate.sh
set -u
cd "$(dirname "${BASH_SOURCE[0]}")"

CONF=/etc/logrotate.d/rsyslog
MAXSIZE=100M

if [ -f "$CONF" ]; then
    if grep -qE '^[[:space:]]*maxsize[[:space:]]' "$CONF"; then
        echo "logrotate: $CONF already has maxsize, unchanged"
    else
        cp -p "$CONF" /tmp/rsyslog.logrotate.before-maxsize
        sed -i "/^[[:space:]]*rotate[[:space:]][[:space:]]*[0-9][0-9]*[[:space:]]*\$/a \\	maxsize $MAXSIZE" "$CONF"
        # Validate through /etc/logrotate.conf, not $CONF alone: Ubuntu sets
        # "su root syslog" only there, and logrotate run as root refuses the
        # rsyslog block on its own because /var/log is group-writable
        # (root:syslog 775). The hourly timer runs /etc/logrotate.conf too.
        if logrotate -d /etc/logrotate.conf >/tmp/rsyslog.logrotate.check 2>&1; then
            echo "logrotate: added 'maxsize $MAXSIZE' to $CONF ($(grep -c maxsize "$CONF") blocks)"
        else
            echo "WARNING: logrotate rejects the edited $CONF -- restoring the original"
            grep -i error /tmp/rsyslog.logrotate.check | head -5
            cp -p /tmp/rsyslog.logrotate.before-maxsize "$CONF"
        fi
    fi
else
    echo "WARNING: $CONF not found -- syslog size bound not applied"
fi

echo "depply logrotate-hourly.timer..."
cp ./logrotate-hourly.service /lib/systemd/system/logrotate-hourly.service
cp ./logrotate-hourly.timer /lib/systemd/system/logrotate-hourly.timer
chmod 644 /lib/systemd/system/logrotate-hourly.service /lib/systemd/system/logrotate-hourly.timer
systemctl daemon-reload
systemctl enable logrotate-hourly.timer
systemctl restart logrotate-hourly.timer
if [ "$(systemctl show logrotate-hourly.timer -p LoadState --value)" != "loaded" ]; then
    echo "WARNING: logrotate-hourly.timer did not load -- check 'systemctl status logrotate-hourly.timer'"
fi
