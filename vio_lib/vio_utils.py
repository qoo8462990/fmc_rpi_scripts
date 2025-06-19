import json
import glob
import os 
import shutil
from vio_lib.TagStorage import TagStorage,TagData
from vio_lib.system_info import CheckServiceStatus
import time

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

def GetTagMissionLoaderStatus(status_file):
    # srv_status = CheckServiceStatus(service_name="mission_from_tag.service")//cause high cpu loading
    # if srv_status is None:
    #     return None
    # if srv_status != "active":
    #     return None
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

class MapConfigLoader:
    def __init__(self,files_storage_directory):
        self.files_storage_directory = files_storage_directory
        os.makedirs(self.files_storage_directory,exist_ok=True)
        if len(self.GetMapList()) == 0:
            self.GenerateExampleMap()
        self.storage = TagStorage()
        self.error = "unknown"
    
    def GenerateExampleMap(self):
        example_file = "/home/avilon/fmc_rpi_scripts/indoor_config/tag_map_example.json"
        dst_file = os.path.join(self.files_storage_directory,"example.json")
        try:
            # Copy the file
            shutil.copy(example_file, dst_file)
        except Exception as e:
            print(f"An error occurred: {e}")
            
    def GetListStr(self):
        return ",".join(self.GetMapList())
    
    def GetMapList(self):
        return [os.path.basename(f).split(".")[0] for f in glob.glob(os.path.join(self.files_storage_directory,"*.json"))]
    
    def GetRtabmapList(self):
        return [os.path.basename(f).split(".")[0] for f in glob.glob(os.path.join("/home/avilon/rtabmap_ws/map_storage/","*.db"))]
    
    def GetMap(self,map_name):
        self.error = "unknown"
        map_list = self.GetMapList()
        if map_name not in map_list:
            print("Map not found: ",map_name)
            self.error = "map not found"
            return None
        
        try:
            config_path = os.path.join(self.files_storage_directory,"{}.json".format(map_name))
            with open(config_path,"r") as file:
                json_data = json.load(file)
                return json_data
        except Exception as e:
            print("Fail to get map config. "+str(e))
            self.error = "unknown"
            return None
        return None
    
    def SaveMap(self,json_data,map_name):
        self.error = "unknown"
        try:
            map_name = map_name.replace(" ","")
            file_path = os.path.join(self.files_storage_directory,"{}.json".format(map_name))
            with open(file_path,"w") as file:
                json.dump(json_data,file)
            if self.storage.SaveJson(json_data):
                return True
            else:
                self.error = self.storage.error
        except Exception as e:
            print("Fail to save map config. "+str(e))
            self.error = "unknown"
        return False
    
    def RemoveMap(self,map_name):
        self.error = "unknown"
        map_list = self.GetMapList()
        if map_name not in map_list:
            print("remove fail. name error")
            return False
        try:
            config_path = os.path.join(self.files_storage_directory,"{}.json".format(map_name))
            os.remove(config_path)
            rtabmap_map_path = f"/home/avilon/rtabmap_ws/map_storage/{map_name}.db"
            if os.path.exists(rtabmap_map_path):
                os.remove(rtabmap_map_path)
            return True
        except Exception as e:
            print("Fail to remove map: ",e)
        return False
        
    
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
        file_list = [os.path.basename(f) for f in glob.glob(self._finder)]
        file_list.sort()
        return ','.join(file_list)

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