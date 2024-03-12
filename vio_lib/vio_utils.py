
def BackEndCsv2MissionVsv(vsv_str):
    pose_str_list = vsv_str.split("\n")
    mission_csv_str = ""
    for pose_str in pose_str_list:
        if len(pose_str.split(","))==5:
            mission_csv_str+=pose_str+",0,''\n"
    return mission_csv_str
