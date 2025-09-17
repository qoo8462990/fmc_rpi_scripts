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

running = True       # global flag to stop threads
last_used = 0        # last used free space snapshot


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
    total, used, free = shutil.disk_usage(path)
    return free / (1024 * 1024)


def check_disk_space(path, interval, min_free_mb):
    """Background thread to monitor free space."""
    global running, last_used
    while running:
        try:
            free_mb = get_free_mb(path)

            if last_used != 0:
                try:
                    # Estimate hours until full (rough)
                    full_used_remind_time = free_mb / ((last_used - free_mb) / (1024 * 1024)) * (interval / 3600)
                    print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} "
                          f"Estimated time until full disk: {full_used_remind_time:.2f} hours")
                except ZeroDivisionError:
                    pass

            if free_mb < min_free_mb:
                print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} "
                      f"Low disk space: {free_mb:.2f} MB left.")
                running = False
                break
            else:
                print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} "
                      f"Disk space is sufficient: {free_mb:.2f} MB left.")

            last_used = free_mb * 1024 * 1024  # store free bytes
            time.sleep(interval)

        except Exception as e:
            print(f"[ERROR] {time.strftime('%Y%m%d-%H%M%S')} Disk monitor error: {e}")
            break


if __name__ == "__main__":

    # --- Check SD card mount before doing anything ---
    if not is_sdcard_mounted("/sdcard"):
        print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} No SDcard mounted.")
        sys.exit(1)

    # --- Ensure save folder exists ---
    if not os.path.exists(SAVE_FOLDER):
        os.makedirs(SAVE_FOLDER)

    # --- Check free space before writing ---
    free_mb = get_free_mb(SAVE_FOLDER)
    if free_mb < MIN_FREE_MB:
        print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Not enough free space: {free_mb:.2f} MB left.")
        sys.exit(1)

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
        with serial.Serial(PORT, BAUDRATE, timeout=1) as ser, open(filename, 'ab') as f:
            while running:
                try:
                    data = ser.read(ser.in_waiting or 1)
                    if data:
                        f.write(data)
                        f.flush()
                except (OSError, IOError, ValueError) as e:
                    print(f"[ERROR] {time.strftime('%Y%m%d-%H%M%S')} Write error: {e}")
                    running = False
                    break

    except serial.SerialException as e:
        print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Serial error: {e}")
    except KeyboardInterrupt:
        print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Interrupted by user. Exiting...")
    finally:
        running = False
        monitor_thread.join(timeout=2)
        print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} Shutdown complete.")

    sys.exit(1)
