import json
import glob
import os 
import shutil
from vio_lib.TagStorage import TagStorage,TagData

def BackEndCsv2MissionCsv(vsv_str):
    pose_str_list = vsv_str.split("\n")
    mission_csv_str = ""
    for pose_str in pose_str_list:
        if len(pose_str)>0:
            # print("pose_str:",pose_str)
            pt = pose_str.split(",")
            pt_len = len(pt)
            new_pt = [0,0,0,0,2.0,0," "]
            new_pt_len=len(new_pt)
            new_pt[:pt_len] =pt
            for i,index_data in enumerate(new_pt):
                mission_csv_str+=str(index_data)
                if i <new_pt_len-1:
                    mission_csv_str+=","
                else:
                    mission_csv_str+="\n"
    return mission_csv_str

class MarkerConfigLoader:
    def __init__(self,config_folder):
        self.config_path = os.path.join(config_folder,"tags_config_app.json")
        self.storage = TagStorage(config_folder)
        
    def GenerateTemplateJson(self):
        print("GenerateTemplateJson:")
        json_data = {
            "Standalone": {
                "tag_dictionary_index": 20,
                "tag_length": 0.16,
                "tags": []
            },
            "MainQuad": {
                "tag_dictionary_index": 20,
                "tag_length": 0.2,
                "tag_indiv_size": 0.06,
                "tags": []
            }
        }
        print(json_data)
        return json_data
    
    def GetConfigJsonData(self):
        if not os.path.exists(self.config_path):
            print("No tag configuration json file find for app")
            return self.GenerateTemplateJson()
        try:
            with open(self.config_path,"r") as file:
                json_data = json.load(file)
                return json_data
        except Exception as e:
            print("Fail to read tag configuration json file for app:",e)
            return None
        
    # def TestConfig(self):
    #     test_file = "/home/avilon/fmc_rpi_scripts/test_tag_config.json"
    #     with open(test_file,"r") as file:
    #         json_data = json.load(file)
    #         self.SaveConfigJsonData(json_data["config_data"])
        
    def SaveConfigJsonData(self,json_data):
        try:
            if not self.storage.LoadJson(json_data):
                print("Error to load json for tag configuration")
                return False
        except Exception as e:
            print("Fail to decode tag configuration: ",e)
            return False
            
        try:
            with open(self.config_path,"w") as f:
                json.dump(json_data, f,indent=2)
        except Exception as e:
            print("Fail to save tag configuration json for app: ",e)
            return False
            
        if not self.storage.Save():
            print("Fail to save tag configuration")
            return False
            
        print("successfully update marker configuration")
        return True
    
class OnboardFileLoader:
    def __init__(self,folder_path,finder_str):
        self._folder_path = folder_path
        self._finder_str = finder_str
        self._finder = '{}/*{}'.format(self._folder_path,self._finder_str)
        print("Init loader. Finder:",self._finder)

    def GetList(self):
        name_list = []
        for filepath in glob.glob(self._finder):
            name_list.append(os.path.splitext(os.path.basename(filepath))[0])
        return  name_list

    def GetListStr(self):
        return ','.join([os.path.basename(f) for f in glob.glob(self._finder)])

    def RemoveFile(self,name):
        file_list = self.GetList()
        # print(file_list)
        if name not in file_list:
            print("remove fail. name error")
            return False
        try:
            os.remove('{}/{}{}'.format(self._folder_path,name,self._finder_str))
        except Exception as e:
            print("An error occurred: ",e)
            return False
        return True
        
class Indoor2DLoader:

    def __init__(self,json_file):
        self.image_path = None
        self.map_config = None
        try:
            with open(json_file,"r") as file:
                json_data = json.load(file)
                self.image_path = json_data["image"]
                self.map_config = json_data["map_config"]
        except:
            print("Fail to load indoor config.")