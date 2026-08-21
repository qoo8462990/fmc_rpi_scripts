import serial
import os
import time
import threading
import shutil
import subprocess
import errno
import sys

PORT = '/dev/FT_PORTD'
BAUDRATE = 921600
SDCARD_MOUNT = '/sdcard'
SDCARD_DEVICE = '/dev/mmcblk0p1'  # fallback only; the live device is read from /proc/self/mounts
SDCARD_UNIT = 'sdcard.mount'      # the systemd unit that owns /sdcard; see service/sdcard.mount
                                  # The filesystem type lives in that unit, not here.
SAVE_FOLDER = os.path.join(SDCARD_MOUNT, 'PPK')
MIN_FREE_MB = 100        # warn below this, and resume recording above it
STOP_FREE_MB = 20        # pause recording below this
CHECK_INTERVAL = 10      # seconds between disk checks
FSYNC_INTERVAL = 2       # seconds between fsync of the recording
RECOVER_INTERVAL = 5     # seconds between mount recovery attempts
REOPEN_INTERVAL = 1      # seconds between attempts to open a new segment
DROP_LOG_INTERVAL = 5    # seconds between "bytes dropped" reports
STATE_TTL = 1.0          # seconds a card-state answer stays usable in the recording loop

running = True                # global flag for threads
space_ok = threading.Event()  # cleared when the card is too full to keep recording
space_ok.set()

_last_device = SDCARD_DEVICE  # updated whenever we see the card mounted
_last_recover = 0.0
_state_cache = (None, 0.0)    # (state, time.monotonic() when probed); see sdcard_state_cached()


def log(level, msg):
    print(f"[{level}] {time.strftime('%Y%m%d-%H%M%S')} {msg}", flush=True)


def _unescape(field):
    """Decode the octal escapes the kernel writes into /proc/self/mounts."""
    for code, char in (('\\040', ' '), ('\\011', '\t'), ('\\012', '\n'), ('\\134', '\\')):
        field = field.replace(code, char)
    return field


def _mount_entry(path):
    """Return (device, fstype) for the filesystem mounted exactly at path, or None."""
    entry = None
    try:
        with open('/proc/self/mounts') as f:
            for line in f:
                parts = line.split()
                # compare the mount point field only; a substring match also hits
                # the device column and unrelated points such as /sdcard_backup
                if len(parts) >= 3 and _unescape(parts[1]) == path:
                    entry = (_unescape(parts[0]), parts[2])  # last match wins if stacked
    except OSError:
        return None
    return entry


def _probe_sdcard_state(path):
    """The real check. Not free -- see sdcard_state() for what os.statvfs() costs here."""
    global _last_device
    entry = _mount_entry(path)
    if entry is None:
        return 'absent'
    device = entry[0]
    if device.startswith('/dev/'):
        _last_device = device
        if not os.path.exists(device):
            return 'stale'
    try:
        os.statvfs(path)
    except OSError:
        return 'stale'
    return 'ok'


def sdcard_state(path=SDCARD_MOUNT):
    """'ok'     - mounted and responding
    'stale'  - still in the mount table but the card is gone (the kernel does not
               unmount on a hot removal, so a plain mount check still says True)
    'absent' - not mounted

    Always probes, and refreshes the cache that sdcard_state_cached() reads. Use this
    where the answer must be current -- the periodic monitor, and straight after asking
    systemd to mount.

    The probe ends in os.statvfs(), which is a round trip into the filesystem. On a
    kernel driver that is an in-memory superblock read and costs nothing worth counting.
    The fleet runs exFAT on a 128 GB card, which mounts through /sbin/mount.exfat: a
    FUSE helper whose single-threaded userspace daemon serves every request, and whose
    statfs walks the allocation bitmap -- one bit per cluster across all 128 GB -- because
    free space is computed rather than stored. There the call
    is expensive enough that its own latency sets the rate of any loop that calls it per
    iteration -- the daemon then runs flat out answering questions about itself. That is
    why the recording loop uses the cached form below.
    """
    global _state_cache
    state = _probe_sdcard_state(path)
    _state_cache = (state, time.monotonic())
    return state


def sdcard_state_cached(path=SDCARD_MOUNT):
    """sdcard_state() for the recording loop, which iterates as fast as the serial port
    delivers bytes. Serves an answer up to STATE_TTL old; a miss probes and refreshes.

    No lock. The monitor thread only ever REPLACES the tuple, so a concurrent reader sees
    either the previous answer or the new one, and both are answers this function is
    entitled to return.

    A card that leaves inside the TTL window surfaces as OSError on the next write, which
    the loop already handles -- and that handler calls invalidate_sdcard_state() so the
    following iteration probes for real instead of trusting a stale 'ok'.
    """
    state, probed_at = _state_cache
    if state is not None and time.monotonic() - probed_at < STATE_TTL:
        return state
    return sdcard_state(path)


def invalidate_sdcard_state():
    """Drop the cached answer so the next cached read probes instead."""
    global _state_cache
    _state_cache = (None, 0.0)


def _run(cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as e:
        log('ERROR', f"{' '.join(cmd)} failed: {e}")
        return False
    if result.returncode != 0:
        log('WARNING', f"{' '.join(cmd)} exited {result.returncode}: {(result.stderr or '').strip()}")
        return False
    return True


def try_recover_mount(state):
    """Ask systemd to (re)mount the card. Rate limited; returns True if usable after.

    /sdcard is owned by the sdcard.mount unit (service/sdcard.mount), so recovery
    is a request to the owner rather than a mount of our own. Mounting directly
    was wrong in two ways:

      * it hardcoded `-t exfat`, duplicating a decision that belongs to the unit.
        Any drift between the two makes the mount fail outright, and because the
        umount -l above had already succeeded, /sdcard was left UNMOUNTED with
        nothing to recover it (systemd does not re-run the unit while the device
        stays present).
      * a bare mount(8) is invisible to systemd, so the unit state and the real
        mount table diverge and the device binding can no longer tear the mount
        down on removal -- reintroducing the stale mount the unit exists to avoid.

    `systemctl restart` handles the stale case on its own: sdcard.mount carries
    LazyUnmount=yes, so the detach succeeds even while other processes still hold
    the dead filesystem open. The filesystem type now lives in one place, the unit.

    --no-block is required, not cosmetic. This service is BindsTo=sdcard.mount, so
    stopping the mount stops US. Waiting for the job would mean waiting for our own
    SIGTERM. Queued in PID 1 the job outlives this process: the mount stops, we are
    stopped with it, the mount starts, and WantedBy=sdcard.mount starts us again on
    a live card. Being restarted here is the intended outcome.

    Note systemd cannot see a stale mount by itself -- the mount table still lists
    it, so the unit stays active and nothing else will ever trigger recovery. That
    is why this path exists at all.
    """
    global _last_recover
    now = time.monotonic()
    if now - _last_recover < RECOVER_INTERVAL:
        return False
    _last_recover = now

    if state == 'absent' and not os.path.exists(_last_device):
        return False  # no card in the slot; nothing for systemd to mount

    action = 'restart' if state == 'stale' else 'start'
    if state == 'stale':
        log('WARNING', f"{SDCARD_MOUNT} is a stale mount (card removed), asking systemd to reset it")
    else:
        log('INFO', f"Asking systemd to start {SDCARD_UNIT}")
    _run(['systemctl', '--no-block', action, SDCARD_UNIT])
    return sdcard_state() == 'ok'


def get_free_mb(path):
    """Return available free space in MB for given path."""
    try:
        return shutil.disk_usage(path).free / (1024 * 1024)
    except OSError:
        return 0.0


def check_disk_space(interval, min_free_mb, stop_free_mb):
    """Background thread to monitor free space and mount status."""
    last_free_mb = None
    last_time = None
    prev_ok = None

    while running:
        try:
            if sdcard_state() != 'ok':
                if prev_ok is not False:
                    log('WARNING', 'SD card unavailable, disk monitoring paused.')
                prev_ok = False
                # forget the previous sample so the estimate is not computed across
                # a remount or a card swap, and unlatch the full-disk stop so a
                # freshly inserted card starts out writable
                last_free_mb = None
                last_time = None
                space_ok.set()
                time.sleep(interval)
                continue

            if prev_ok is False:
                log('INFO', 'SD card available again.')
            prev_ok = True

            free_mb = get_free_mb(SDCARD_MOUNT)
            now = time.monotonic()

            if last_free_mb is not None and now > last_time:
                consumed = last_free_mb - free_mb
                if consumed > 0:
                    hours = (free_mb / consumed) * ((now - last_time) / 3600.0)
                    log('INFO', f"Estimated time until full disk: {hours:.2f} hours")
            last_free_mb = free_mb
            last_time = now

            if free_mb < stop_free_mb:
                if space_ok.is_set():
                    log('ERROR', f"Only {free_mb:.2f} MB left, pausing recording.")
                space_ok.clear()
            elif free_mb >= min_free_mb:
                if not space_ok.is_set():
                    log('INFO', f"{free_mb:.2f} MB free, resuming recording.")
                space_ok.set()
                log('INFO', f"Disk space is sufficient: {free_mb:.2f} MB left.")
            else:
                log('WARNING', f"Low disk space: {free_mb:.2f} MB left.")

        except Exception as e:
            log('ERROR', f"Disk monitor error: {e}")

        time.sleep(interval)


def next_filename():
    """Return an unused segment name. A new one is taken per recording segment so
    two sessions separated by a card swap never land in the same file."""
    index = 0
    while True:
        stamp = time.strftime('%Y%m%d%H%M%S')
        if index == 0:
            name = os.path.join(SAVE_FOLDER, '%s_ppk.raw' % stamp)
        else:
            name = os.path.join(SAVE_FOLDER, '%s_ppk_%d.raw' % (stamp, index))
        if not os.path.exists(name):
            return name
        index += 1


def open_segment():
    """Open a new segment, verifying the descriptor really landed on the SD card."""
    try:
        os.makedirs(SAVE_FOLDER, exist_ok=True)
        name = next_filename()
        f = open(name, 'ab')
    except OSError as e:
        log('ERROR', f"Cannot open recording file: {e}")
        return None

    try:
        # the card can drop between the mount check and this open, in which case we
        # just created the file on the root filesystem, hidden under a later mount
        if os.fstat(f.fileno()).st_dev != os.stat(SDCARD_MOUNT).st_dev:
            raise OSError(errno.EXDEV, 'file did not land on the SD card')
    except OSError as e:
        log('WARNING', f"Discarding {name}: {e}")
        close_segment(f)
        try:
            if os.path.getsize(name) == 0:
                os.unlink(name)
        except OSError:
            pass
        return None

    log('INFO', f"Recording to: {name}")
    return f


def close_segment(f):
    for step in (lambda: f.flush(), lambda: os.fsync(f.fileno()), lambda: f.close()):
        try:
            step()
        except (OSError, ValueError):
            pass  # a dead card fails every one of these; the close still has to happen


if __name__ == "__main__":

    log('INFO', f"PPK recorder starting on {PORT} at {BAUDRATE} baud, saving under {SAVE_FOLDER}")

    monitor_thread = threading.Thread(
        target=check_disk_space,
        args=(CHECK_INTERVAL, MIN_FREE_MB, STOP_FREE_MB)
    )
    monitor_thread.daemon = True
    monitor_thread.start()

    f = None
    last_fsync = time.monotonic()
    last_open = 0.0
    last_drop_log = time.monotonic()
    dropped = 0

    try:
        with serial.Serial(PORT, BAUDRATE, timeout=1) as ser:
            while running:
                # always drain the port first: at this baud rate a stalled reader
                # overruns the driver buffer within seconds, and the backlog would
                # then be written after a remount as though it were current data
                try:
                    data = ser.read(ser.in_waiting or 1)
                except serial.SerialException as e:
                    log('ERROR', f"Serial read failed: {e}")
                    break

                state = sdcard_state_cached()
                if state != 'ok' or not space_ok.is_set():
                    if f is not None:
                        reason = 'SD card ' + state if state != 'ok' else 'disk full'
                        log('WARNING', f"Recording stopped: {reason}")
                        close_segment(f)
                        f = None
                    if state != 'ok':
                        try_recover_mount(state)

                    dropped += len(data)
                    now = time.monotonic()
                    if dropped and now - last_drop_log >= DROP_LOG_INTERVAL:
                        log('WARNING', f"Dropped {dropped} bytes while unable to record.")
                        dropped = 0
                        last_drop_log = now
                    continue

                if f is None:
                    now = time.monotonic()
                    if now - last_open < REOPEN_INTERVAL:
                        dropped += len(data)
                        continue
                    last_open = now
                    f = open_segment()
                    if f is None:
                        dropped += len(data)
                        continue
                    last_fsync = now
                    if dropped:
                        log('WARNING', f"Dropped {dropped} bytes before this segment.")
                        dropped = 0

                if not data:
                    continue

                try:
                    f.write(data)
                    f.flush()
                    now = time.monotonic()
                    if now - last_fsync >= FSYNC_INTERVAL:
                        # flush() only reaches the page cache; without fsync a card
                        # pull or a power cut loses everything written since the last one
                        os.fsync(f.fileno())
                        last_fsync = now
                except OSError as e:
                    log('ERROR', f"Write error: {e}")
                    invalidate_sdcard_state()
                    close_segment(f)
                    f = None
                    if e.errno == errno.ENOSPC:
                        space_ok.clear()

    except serial.SerialException as e:
        log('WARNING', f"Serial error: {e}")
    except KeyboardInterrupt:
        log('WARNING', 'Interrupted by user. Exiting...')
    finally:
        running = False
        if f is not None:
            close_segment(f)
        if dropped:
            log('WARNING', f"Dropped {dropped} bytes while unable to record.")
        monitor_thread.join(timeout=2)
        log('INFO', 'Shutdown complete.')

    sys.exit(0)
