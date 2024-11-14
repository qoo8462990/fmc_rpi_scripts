import os
import json
import time

def GetWmsUploadStatus(status_file):
    if not os.path.exists(status_file):
        return None
    
    try:
        with open(status_file,"r") as file:
            json_data = json.load(file)
            last_update_time = float(json_data["update_time"])
            if time.time()-last_update_time>10:
                return None
            return json_data
            
    except Exception as e:
        print(e)
        return None
    
    return None