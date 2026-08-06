#!/bin/sh
# record_dmesg.sh - capture kernel log to /data with a per-boot incrementing index.
# The device has no network/RTC sync, so file timestamps are unreliable;
# the numeric index in the filename tells you which log is most recent.

LOG_DIR=/data/dmesg_logs
MAX_LOGS=50                 # keep at most this many boot logs
MAX_BYTES=104857600         # stop capturing after 100 MB in one boot

mkdir -p "$LOG_DIR"

# Find highest existing index and increment (strip leading zeros to avoid octal)
last=$(ls "$LOG_DIR" 2>/dev/null | sed -n 's/^dmesg_\([0-9][0-9]*\)\.log$/\1/p' | sort -n | tail -1)
last=$(echo "$last" | sed 's/^0*//')
next=$((${last:-0} + 1))
LOG_FILE="$LOG_DIR/dmesg_$(printf '%05d' "$next").log"

# Rotate: delete oldest logs beyond MAX_LOGS
count=$(ls "$LOG_DIR"/dmesg_*.log 2>/dev/null | wc -l)
while [ "$count" -ge "$MAX_LOGS" ]; do
    rm -f "$(ls "$LOG_DIR"/dmesg_*.log | sort | head -1)"
    count=$((count - 1))
done

{
    echo "=== dmesg capture #$next ==="
    echo "=== system date: $(date) (may be wrong - no NTP) ==="
    echo "=== uptime at capture start: $(cut -d' ' -f1 /proc/uptime)s ==="
} > "$LOG_FILE"

ln -sf "$(basename "$LOG_FILE")" "$LOG_DIR/latest.log"
sync

# /dev/kmsg replays the full ring buffer, then follows new messages.
# Line format: "pri,seq,usec,flags;message" (+ continuation lines starting with space).
exec cat /dev/kmsg | awk -v max="$MAX_BYTES" '
    /^ / { next }                       # skip metadata continuation lines
    {
        semi = index($0, ";")
        n = split(substr($0, 1, semi - 1), a, ",")
        msg = substr($0, semi + 1)
        printf "[%5d.%06d] %s\n", a[3] / 1000000, a[3] % 1000000, msg
        fflush()
        total += length(msg) + 16
        if (total > max) { print "=== size limit reached, capture stopped ==="; exit }
    }' >> "$LOG_FILE"
