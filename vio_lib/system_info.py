import os
import shutil

def GetDiskFreeSpaceInfo(path):
    total, used, free = shutil.disk_usage(path)
    info={}
    info["disk_free"] = int(free/ (1024 ** 3))
    info["disk_used"] = int(used/ (1024 ** 3))
    return info
