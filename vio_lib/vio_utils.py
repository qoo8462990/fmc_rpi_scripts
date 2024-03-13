import json

def BackEndCsv2MissionVsv(vsv_str):
    pose_str_list = vsv_str.split("\n")
    mission_csv_str = ""
    for pose_str in pose_str_list:
        if len(pose_str.split(","))==5:
            mission_csv_str+=pose_str+",0,''\n"
    return mission_csv_str


class Indoor2DLoader:

    def __init__(self,json_file):
        with open(json_file,"r") as file:
            json_data = json.load(file)
            self.image_path = json_data["image"]
            self.map_config = json_data["map_config"]