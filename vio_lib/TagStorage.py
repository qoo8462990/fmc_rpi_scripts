import os 
import json
import yaml
import numpy as np
import glob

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

class TagMainQuadStore:
    def __init__(self):
        self.tags = []
        self.members_dict = {}
        self.tag_length = 0.4
        self.main_quad_indiv_size = 0.2
        self.tag_dictionary_index = 0
         
    def GenerateMainQuadConfig(self):
        tag_MainQuads = []
        # tag_coor_factor = self.tag_length/1.41421356  # Use the diagonal of the 'cross shape' as the length
        tag_coor_factor = self.tag_length / 2  # Use the horizontal/vertical lines of the 'cross shape' as the length

        for tag in self.tags:
            main_quad = TagMainQuad()
            main_quad.main_id = tag.id
            main_quad.main_size = self.main_quad_indiv_size
            main_quad.pose_x = tag.x
            main_quad.pose_y = tag.y
            main_quad.pose_z = tag.z
            q = tag.GetQuaternions()
            main_quad.pose_qx = float(q[0])
            main_quad.pose_qy = float(q[1])
            main_quad.pose_qz = float(q[2])
            main_quad.pose_qw = float(q[3])
            if tag.id in self.members_dict:
                members_list = self.members_dict[tag.id]
                for member in members_list:
                    member_id,x,y,z = member
                    main_quad.AddLayoutTag(member_id,self.main_quad_indiv_size,x,y,z,1,0,0,0) 
            else:
                main_quad.AddLayoutTag(200,self.main_quad_indiv_size,-tag_coor_factor,tag_coor_factor,0,1,0,0,0)
                main_quad.AddLayoutTag(201,self.main_quad_indiv_size,-2*tag_coor_factor,0,0,1,0,0,0)
                main_quad.AddLayoutTag(202,self.main_quad_indiv_size,-tag_coor_factor,-tag_coor_factor,0,1,0,0,0)
           
            tag_MainQuads.append(main_quad.GenMainQuadDict())
        return tag_MainQuads
    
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

class TagStandaloneStore:
    def __init__(self):
        self.tags = []
        self.tag_length = 0.16
        self.tag_dictionary_index = 0
    
    def GenerateStandaloneConfig(self):
        standalone_tags  = []
        for tag in self.tags:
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
        return standalone_tags
    

class TagStorage:

    def __init__(self):
        self.rtamap_tags_config_path = "/home/avilon/rtabmap_ws/map_storage/tags_config.json"
        self.apriltag_ros_config_paths = []
        self.apriltag_ros_config_paths.append("/home/avilon/rtabmap_ws/map_storage/tag_detection_setting.yaml")
        self.apriltag_ros_config_paths.append("/home/avilon/tag_correction_ws/tag_config/tag_detection_setting.yaml")
        # rtabmap_marker_parameter
        self.rtabmap_tag_length = 0.16
        self.rtabmap_tag_dictionary_index = 0
        self.rtabmap_tag_maxRange = 2.0
        #
        
        self.standalone_store = TagStandaloneStore()
        self.mainquad_store = TagMainQuadStore()
        self.error = "unknown"
    
    def SaveJson(self,json_data):
        self.error = "unknown"
        try:
            if not self.LoadJson(json_data):
                return False
            if not self.SaveRtabmapTagJsonConfig():
                self.error = "save map's tag config error"
                return False
            if not self.SaveApriltagConfig():
                return False
        except Exception as e:
            print("Fail to save config. "+str(e))
            return False
        return True
    
    def SaveApriltagConfig(self):
        
        Target_dictionary_index = self.standalone_store.tag_dictionary_index
        
        if Target_dictionary_index not in APRITLTAG_SUPPORT_MAP:
            print("Current dictionary do not support aprilttag configuration")
            self.error = "Type index error"
            return False 
        
        yaml_data = {}
        try:
            yaml_data["tag_family"] = APRITLTAG_SUPPORT_MAP[Target_dictionary_index]
            
            standalone_tags = self.standalone_store.GenerateStandaloneConfig()
            if len(standalone_tags)>0:
                yaml_data["standalone_tags"] = standalone_tags
                
            tag_MainQuads = self.mainquad_store.GenerateMainQuadConfig()
            if len(tag_MainQuads)>0:
                yaml_data["tag_MainQuads"] = tag_MainQuads
            
            for config_path in self.apriltag_ros_config_paths:
                print("Saving ",config_path)
                if os.path.isdir(os.path.dirname(config_path)):
                    with open(config_path, 'w') as file:
                        yaml.dump(yaml_data, file)
                else:
                    print("[Warning] Apriltag ros configuration directory not found: ",config_path)
            return True
        except Exception as e:
            print("Save apriltag configuration fail: "+str(e))
        return False
        
    def SaveRtabmapTagJsonConfig(self):
        try:
            json_data = {}
            json_data["tag_length"] = self.rtabmap_tag_length
            json_data["tag_dictionary_index"]= self.rtabmap_tag_dictionary_index
            json_data["tag_maxRange"] = self.rtabmap_tag_maxRange
            tags_data = []
            for data in self.standalone_store.tags:
                tags_data.append(data.GetList())
            for data in self.mainquad_store.tags:
                tags_data.append(data.GetList())
            json_data["tags"] = tags_data

            if os.path.isdir(os.path.dirname(self.rtamap_tags_config_path)):
                print("Saving ",self.rtamap_tags_config_path)
                with open(self.rtamap_tags_config_path,"w") as f:
                    json.dump(json_data, f,indent=2)
            else:
                print("[Warning] Rtabmap configuration directory not found.")
            return True
        except Exception as e:
            print("Save tag data fail: "+str(e))
        return False
    
    def LoadJson(self,json_data):
        if "Standalone" in json_data:
            standalone_data = json_data["Standalone"]
            self.standalone_store.tag_length = float(standalone_data["tag_length"])
            self.standalone_store.tag_dictionary_index = int(standalone_data["tag_dictionary_index"])
            self.standalone_store.tags = [] #clear tags
            tags_data = standalone_data["tags"]
            for tag in tags_data:
                data = TagData.GenerateFromList(tag)
                self.standalone_store.tags.append(data)
        if "MainQuad" in json_data:
            mainquad_data = json_data["MainQuad"]
            self.mainquad_store.tag_length = float(mainquad_data["tag_length"])
            self.mainquad_store.tag_dictionary_index = int(mainquad_data["tag_dictionary_index"])
            self.mainquad_store.main_quad_indiv_size = float(mainquad_data["tag_indiv_size"])
            self.mainquad_store.tags = [] #clear tags
            self.mainquad_store.members_dict = {}
            tags_data = mainquad_data["tags"]
            for tag in tags_data:
                main_tags = tag[:7]
                data = TagData.GenerateFromList(tag)
                self.mainquad_store.tags.append(data)
                main_id = tag[0]
                if len(tag) > 7 :
                    member_tags_data = tag[7]
                    if not isinstance(member_tags_data,list):
                        return False
                    if len(member_tags_data) < 3:#need at least 3 members
                        return False
                    self.mainquad_store.members_dict[main_id] = []
                    for member_data in member_tags_data:
                        if len(member_data) != 4:#id,x,y,z
                            return False
                        self.mainquad_store.members_dict[main_id].append(member_data)

        return True