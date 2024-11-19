import os
import shutil
import subprocess

def CheckServiceStatus(service_name,debug=False):
    try:
        result = subprocess.run(['systemctl', 'is-active', service_name], 
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        status = result.stdout.strip()
        if result.returncode == 0:
            if debug:
                print(f"The service '{service_name}' is active: {status}")
        else:
            if debug:
                print(f"The service '{service_name}' is not active: {status} (Error: {result.stderr.strip()})")
        return status
    except FileNotFoundError:
        if debug:
            print("Systemctl command not found. Is systemd installed?")
        return None
    
def GetDiskFreeSpaceInfo(path):
    total, used, free = shutil.disk_usage(path)
    info={}
    info["disk_free"] = int(free/ (1024 ** 3))
    info["disk_used"] = int(used/ (1024 ** 3))
    return info
