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

class CapabilitiesCache:
    """system_info.capabilities (calibration features), re-read at most every
    `ttl_s` seconds: system_info is published at 1 Hz."""
    def __init__(self, ttl_s=5.0, read=None, clock=None):
        from vio_lib.calibration_jobs import current_capabilities
        import time
        self.ttl_s = ttl_s
        self._read = read or current_capabilities
        self._clock = clock or time.monotonic
        self._at = None
        self._value = None

    def get(self):
        now = self._clock()
        if self._at is None or now - self._at >= self.ttl_s:
            try:
                self._value = self._read()
            except Exception as e:
                print("capabilities read failed:", e)
            self._at = now
        return self._value

_capabilities_cache = None

def GetCapabilities():
    global _capabilities_cache
    if _capabilities_cache is None:
        _capabilities_cache = CapabilitiesCache()
    return _capabilities_cache.get()
