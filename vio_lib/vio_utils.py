import json
import glob
import os 

def BackEndCsv2MissionCsv(vsv_str):
    pose_str_list = vsv_str.split("\n")
    mission_csv_str = ""
    for pose_str in pose_str_list:
        if len(pose_str.split(","))==5:
            mission_csv_str+=pose_str+",0,''\n"
    return mission_csv_str

class MarkerConfigLoader:
    def __init__(self,config_path):
        self.config_path = config_path
    
    def GetConfigJsonData(self):
        if not os.path.exists(self.config_path):
            return None
        with open(self.config_path,"r") as file:
            json_data = json.load(file)
            return json_data

    def SaveConfigJsonData(self,json_data):
        with open(self.config_path,"w") as file:
            json.dump(json_data,file,indent=2)


class OnboardMissionLoader:
    def __init__(self,mission_folder_path):
        self._mission_folder_path = mission_folder_path
        self._mission_finder = '{}/*.mission'.format(self._mission_folder_path)

    def GetMissionList(self):
        mission_name_list = []
        for filepath in glob.glob(self._mission_finder):
            mission_name_list.append(os.path.splitext(os.path.basename(filepath))[0])
        return  mission_name_list

    def GetMissionListStr(self):
        return ','.join([os.path.basename(f) for f in glob.glob(self._mission_finder)])

    def RemoveMission(self,name):
        missino_list = self.GetMissionList()
        if name not in missino_list:
            return False
        try:
            os.remove('{}/{}.mission'.format(self._mission_folder_path,name))
        except Exception as e:
            print("An error occurred: ",e)
            return False
        return True
        
class Indoor2DLoader:

    def __init__(self,json_file):
        with open(json_file,"r") as file:
            json_data = json.load(file)
            self.image_path = json_data["image"]
            self.map_config = json_data["map_config"]