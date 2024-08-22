import os 
import json
import yaml
import yaml
import numpy as np

def quaternion_from_euler(ai, aj, ak):
    # Assuming axes is always 'rzyx' for this example
    #input should be [yaw , pitch ,roll]
    # return [x, y, z, w]
    ci = np.cos(ai / 2.0)
    si = np.sin(ai / 2.0)
    cj = np.cos(aj / 2.0)
    sj = np.sin(aj / 2.0)
    ck = np.cos(ak / 2.0)
    sk = np.sin(ak / 2.0)

    q = np.empty((4,))
    q[3] = ci * cj * ck + si * sj * sk
    q[0] = ci * cj * sk - si * sj * ck
    q[1] = ci * sj * ck + si * cj * sk
    q[2] = si * cj * ck - ci * sj * sk

    return q

RTABMAP_TAG_MAP = {
    0: "DICT_ARUCO_4X4_50",
    1: "DICT_ARUCO_4X4_100",
    2: "DICT_ARUCO_4X4_250",
    3: "DICT_ARUCO_4X4_1000",
    4: "DICT_ARUCO_5X5_50",
    5: "DICT_ARUCO_5X5_100",
    6: "DICT_ARUCO_5X5_250",
    7: "DICT_ARUCO_5X5_1000",
    8: "DICT_ARUCO_6X6_50",
    9: "DICT_ARUCO_6X6_100",
    10: "DICT_ARUCO_6X6_250",
    11: "DICT_ARUCO_6X6_1000",
    12: "DICT_ARUCO_7X7_50",
    13: "DICT_ARUCO_7X7_100",
    14: "DICT_ARUCO_7X7_250",
    15: "DICT_ARUCO_7X7_1000",
    16: "DICT_ARUCO_ORIGINAL",
    17: "DICT_APRILTAG_16h5",
    18: "DICT_APRILTAG_25h9",
    19: "DICT_APRILTAG_36h10",
    20: "DICT_APRILTAG_36h11"
}

APRITLTAG_SUPPORT_MAP = {
    17: "tag16h5",
    18: "tag25h9",
    20: "tag36h11"
}

class TagMainQuad:
    def __init__(self):
        self.main_id = 0
        self.main_size = 0
        self.pose_x = 0
        self.pose_y = 0
        self.pose_z = 0
        self.pose_qw = 1
        self.pose_qx = 0
        self.pose_qy = 0
        self.pose_qz = 0
        self.layout = []
    
    def AddLayoutTag(self,ID,size,x,y,z,qw,qx,qy,qz):
        layout_dict = {} 
        layout_dict["id"] = ID
        layout_dict["size"] = float(size)
        layout_dict["x"] = float(x)
        layout_dict["y"] = float(y)
        layout_dict["z"] = float(z)
        layout_dict["qw"] = float(qw)
        layout_dict["qx"] = float(qx)
        layout_dict["qy"] = float(qy)
        layout_dict["qz"] = float(qz)
        self.layout.append(layout_dict)
        
    def GenMainQuadDict(self):
        result = {}
        result["name"] = "Mainquad_"+str(self.main_id)
        result["MainID"] = self.main_id
        result["MainSize"] = float(self.main_size)
        result["main_x"] = self.pose_x
        result["main_y"] = self.pose_y
        result["main_z"] = self.pose_z
        result["main_qw"] = self.pose_qw
        result["main_qx"] = self.pose_qx
        result["main_qy"] = self.pose_qy
        result["main_qz"] = self.pose_qz
        result["layout"] = []
        for layout_dict in self.layout:
            result["layout"].append(layout_dict)
        return result
    
class TagData:

    def __init__(self):
        self.id = 0
        self.x = 0
        self.y = 0
        self.z = 0
        self.roll = 0
        self.pitch = 0
        self.yaw = 0

    def GetQuaternions(self):
        quaternion = quaternion_from_euler(self.yaw, self.pitch, self.roll)
        return quaternion
        
    @staticmethod
    def GenerateFromList(data_list):
        data = TagData()
        data.id = int(data_list[0])
        data.x = float(data_list[1])
        data.y = float(data_list[2])
        data.z = float(data_list[3])
        data.roll = float(data_list[4])
        data.pitch = float(data_list[5])
        data.yaw = float(data_list[6])
        return data

    def GetList(self):
        return [self.id,self.x,self.y,self.z,self.roll,self.pitch,self.yaw]

class TagStorage:

    def __init__(self,file_config_folder):
        self.json_file_path = os.path.join(file_config_folder,"tags_config.json")
        self.apriltag_ros_config_path = os.path.join(file_config_folder,"tag_detection_setting.yaml")
        self._tags = []
        self.tag_length = 0.16
        self.tag_dictionary_index = 0
        self.tag_maxRange = 2.0

    def GetTagsList(self):
        return self._tags

    def AddTag(self,tag_data):
        self._tags.append(tag_data)
    
    def RemoveTag(self,index):
        try:
            del self._tags[index]
        except Exception as e:
            print("Remove tag fail: "+str(e))

    def ClearTags(self):
        del self._tags[:]
    
    def Save(self):
        if not self.SaveTagJsonData():
            return False
        if not self.SaveApriltagConfig():
            return False
        return True
    
    def SaveApriltagConfig(self):
        if self.tag_dictionary_index not in APRITLTAG_SUPPORT_MAP:
            print("Current dictionary do not support aprilttag configuration")
            return True #ignore with warning
        
        yaml_data = {}
        try:
            yaml_data["tag_family"] = APRITLTAG_SUPPORT_MAP[self.tag_dictionary_index]
            standalone_tags  = []
            for tag in self._tags:
                tag_data = {}
                tag_data["id"] = tag.id
                tag_data["size"] = float(self.tag_length)
                tag_data["name"] = "tag_{}".format(int(tag.id))
                tag_data["x"] = tag.x
                tag_data["y"] = tag.y
                tag_data["z"] = tag.z
                q = tag.GetQuaternions()
                tag_data["qx"] = float(q[0])
                tag_data["qy"] = float(q[1])
                tag_data["qz"] = float(q[2])
                tag_data["qw"] = float(q[3])
                standalone_tags.append(tag_data)
                
            if len(standalone_tags)>0:
                yaml_data["standalone_tags"] = standalone_tags
            
            with open(self.apriltag_ros_config_path, 'w') as file:
                yaml.dump(yaml_data, file)

            return True
        except Exception as e:
            print("Save apriltag configuration fail: "+str(e))
            return False
        
    def SaveTagJsonData(self):
        try:
            json_data = {}
            json_data["tag_length"] = self.tag_length
            json_data["tag_dictionary_index"]= self.tag_dictionary_index
            json_data["tag_maxRange"] = self.tag_maxRange
            tags_data = []
            for data in self._tags:
                tags_data.append(data.GetList())
            json_data["tags"] = tags_data

            with open(self.json_file_path,"w") as f:
                json.dump(json_data, f,indent=2)
            return True
        except Exception as e:
            print("Save tag data fail: "+str(e))
            return False
    
    def LoadJson(self,json_data):
        self.tag_length = float(json_data["tag_length"])
        self.tag_dictionary_index = int(json_data["tag_dictionary_index"])
        self.tag_maxRange = float(json_data["tag_maxRange"])
        tags_data = json_data["tags"]
        self.ClearTags()
        for tag in tags_data:
            data = TagData.GenerateFromList(tag)
            self.AddTag(data)
                    
    def Load(self):
        try:
            with open(self.json_file_path, 'r') as f:
                json_data = json.load(f)
                self.LoadJson(json_data)
                return True
        except Exception as e:
            print("Load tag data fail: "+str(e))
            return False
            