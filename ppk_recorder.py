import serial
import os
import time
import threading
import shutil
import sys

PORT = '/dev/FT_PORTD'
BAUDRATE = 921600
SAVE_FOLDER = '/sdcard/PPK/'
MIN_FREE_MB = 100  # minimum space required (in MB)
CHECK_INTERVAL = 10  # seconds

running = True  # global flag to stop threads
last_used = 0  # last used time for the disk space check

def check_disk_space(path, interval, min_free_mb):
    global running, last_used
    while running:
        total, used, free = shutil.disk_usage(path)
        free_mb = free / (1024 * 1024)
        
        if(last_used != 0):
            try:
                full_used_remind_time = free / (last_used - free) * 10 / 60 /60
                print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} Estimated time until full disk: {full_used_remind_time:.2f} hours")
            except ZeroDivisionError:
                pass
        
        if free_mb < min_free_mb:
            print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Low disk space: {free_mb:.2f} MB left.")
            running = False
        else:
            print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} Disk space is sufficient: {free_mb:.2f} MB left.")

        last_used = free
        time.sleep(interval)
    else:
        sys.exit(1)


if __name__ == "__main__":

    if not os.path.exists('/sdcard'):
        print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} No SDcard found.")
        sys.exit(1)

    if not os.path.exists(SAVE_FOLDER):
        os.makedirs(SAVE_FOLDER)

    index = 0
    while True:
        if(index == 0):
            filename = os.path.join(SAVE_FOLDER, '%s_ppk.raw' % (time.strftime('%Y%m%d%H%M%S')))
        else:
            filename = os.path.join(SAVE_FOLDER, '%s_ppk_%d.raw' % (time.strftime('%Y%m%d%H%M%S'), index))
        if not os.path.exists(filename):
            break
        index += 1

    print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} Saving to: {filename}")

    # Start background thread
    monitor_thread = threading.Thread(target=check_disk_space, args=(SAVE_FOLDER, CHECK_INTERVAL, MIN_FREE_MB))
    monitor_thread.daemon = True
    monitor_thread.start()

    try:
        with serial.Serial(PORT, BAUDRATE, timeout=1) as ser, open(filename, 'ab') as f:
            while True:
                try:
                    data = ser.read(ser.in_waiting or 1)
                    if data:
                        f.write(data)
                        f.flush()
                except (OSError, IOError, ValueError) as e:
                    print(f"[ERROR] {time.strftime('%Y%m%d-%H%M%S')} Write error: {e}")
                    running = False
                    monitor_thread.join()
                    break

    except serial.SerialException as e:
        print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Serial error: {e}")
    except KeyboardInterrupt:
        print(f"[WARNING] {time.strftime('%Y%m%d-%H%M%S')} Interrupted by user. Exiting...")
    finally:
        running = False
        monitor_thread.join()

        print(f"[INFO] {time.strftime('%Y%m%d-%H%M%S')} Shutdown complete.")

    sys.exit(1)