import serial
import os
import time
import threading
import shutil
import sys

PORT = '/dev/FT_PORTD'
BAUDRATE = 921600
SAVE_FOLDER = '/sdcard/PPK/'
MIN_FREE_MB = 100   # minimum free space required (in MB)
CHECK_INTERVAL = 10 # seconds

running = True       # global flag for threads
last_used = 0        # last free space snapshot


def is_sdcard_mounted(path="/sdcard"):
    """Check if SD card is mounted by reading /proc/mounts."""
    if not os.path.exists(path):
        return False
    try:
        with open("/proc/mounts") as f:
            mounts = f.read()
        return any(path in line for line in mounts.splitlines())
    except Exception:
        return os.path.ismount(path)


def get_free_mb(path):
    """Return available free space in MB for given path."""
    try:
        total, used, free = shutil.disk_usage(path)
        return free / (1024 * 1024)
    except FileNotFoundError:
        return 0


def check_disk_space(path, interval, min_free_mb):
    """Background thread to monitor free space and mount status."""
    global running, last_used
    while running:
        try:
            if not is_sdcard_mounted("/sdcard"):
                print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} SDcard not mounted.")
                time.sleep(interval)
                continue

            free_mb = get_free_mb(path)

            if last_used != 0:
                try:
                    # Estimate hours until full (rough)
                    delta = (last_used - free_mb * 1024 * 1024) / (1024 * 1024)
                    if delta > 0:
                        full_used_remind_time = free_mb / delta * (interval / 3600)
                        print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} "
                              f"Estimated time until full disk: {full_used_remind_time:.2f} hours")
                except ZeroDivisionError:
                    pass

            if free_mb < min_free_mb:
                print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} "
                      f"Low disk space: {free_mb:.2f} MB left.")
            else:
                print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} "
                      f"Disk space is sufficient: {free_mb:.2f} MB left.")

            last_used = free_mb * 1024 * 1024  # store free bytes
            time.sleep(interval)

        except Exception as e:
            print(f"[ERROR] {time.strftime('%Y%m%d-%H%M%S')} Disk monitor error: {e}")
            time.sleep(interval)


if __name__ == "__main__":

    # --- Ensure save folder exists if mounted ---
    if is_sdcard_mounted("/sdcard") and not os.path.exists(SAVE_FOLDER):
        os.makedirs(SAVE_FOLDER, exist_ok=True)

    # --- Generate unique filename ---
    index = 0
    while True:
        if index == 0:
            filename = os.path.join(SAVE_FOLDER, '%s_ppk.raw' % time.strftime('%Y%m%d%H%M%S'))
        else:
            filename = os.path.join(SAVE_FOLDER, '%s_ppk_%d.raw' % (time.strftime('%Y%m%d%H%M%S'), index))
        if not os.path.exists(filename):
            break
        index += 1

    print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} Saving to: {filename}")

    # --- Start disk monitor ---
    monitor_thread = threading.Thread(
        target=check_disk_space,
        args=(SAVE_FOLDER, CHECK_INTERVAL, MIN_FREE_MB)
    )
    monitor_thread.daemon = True
    monitor_thread.start()

    try:
        with serial.Serial(PORT, BAUDRATE, timeout=1) as ser:
            f = None
            while running:
                try:
                    if not is_sdcard_mounted("/sdcard"):
                        if f:
                            f.close()
                            f = None
                        time.sleep(1)
                        continue

                    if f is None:
                        os.makedirs(SAVE_FOLDER, exist_ok=True)
                        f = open(filename, 'ab')

                    data = ser.read(ser.in_waiting or 1)
                    if data and f:
                        f.write(data)
                        f.flush()

                except (OSError, IOError, ValueError) as e:
                    print(f"[ERROR] {time.strftime('%Y%m%d-%H%M%S')} Write error: {e}")
                    if f:
                        f.close()
                        f = None
                    time.sleep(1)

    except serial.SerialException as e:
        print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Serial error: {e}")
    except KeyboardInterrupt:
        print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Interrupted by user. Exiting...")
    finally:
        running = False
        monitor_thread.join(timeout=2)
        print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} Shutdown complete.")

    sys.exit(0)
