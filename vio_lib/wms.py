import os
import json
import time
from vio_lib.system_info import CheckServiceStatus

def GetWmsUploadStatus(status_file):
    srv_status = CheckServiceStatus(service_name="wms_upload_srv.service")
    if srv_status is None:
        return None
    if srv_status != "active":
        return None
    if not os.path.exists(status_file):
        return None
    
    try:
        with open(status_file,"r") as file:
            json_data = json.load(file)
            return json_data
            
    except Exception as e:
        print(e)
        return None
    
    return None