import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import os
import configuration
import sys
import pytz
import datetime
import socket
import crcmod
import avilink
import serial
import base
from struct import *
import atexit
from numpy import base_repr
import subprocess
import ast
import json
import io
import shutil
from pathlib import Path
from os import walk
import yaml
import base64
import ssl

from vio_lib.vio_utils import BackEndCsv2MissionCsv,Indoor2DLoader,OnboardFileLoader,MapConfigLoader,GetTagMissionLoaderStatus
from vio_lib.system_info import GetDiskFreeSpaceInfo,GetCapabilities
from vio_lib.calibration_jobs import CalibrationJobs,CALIBRATION_PKG_IDS
from vio_lib.wms import GetWmsUploadStatus

indoor2Dconfig = Indoor2DLoader("/home/avilon/fmc_rpi_scripts/indoor_config/setting.json")
missionLoader = OnboardFileLoader("/home/avilon/indoor_gcs_python/src/avilon_ground_control/scripts/missions",".mission")
map_config_loader = MapConfigLoader("/home/avilon/fmu_map_storage")

# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
	data = yaml.safe_load(file)

# Access the value on line 11 (/dev/ttyUSB1)
port_value = data['fc_info']['port']

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()


def run_command(cmd):
	proc = subprocess.Popen(cmd,
		stdout = subprocess.PIPE,
		stderr = subprocess.PIPE,
	)
	stdout, stderr = proc.communicate()
 
	return proc.returncode, stdout, stderr

def get_Host_name_IP():
		f=open('/home/avilon_server/dronenet/configuration')
		lines=f.readlines()
		_device_name = lines[0].split('\n')
		_broker_address = lines[1].split('\n')
		return _broker_address[0]
def get_utc_time():
		return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)
######################################################################################
def on_connect(client, userdata, flags, rc):
	if rc == 0: 
		try:
			client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/vio_mission_upload")
			client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/vio_mission_select")
			client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/rtab_map")
			client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/fmc_cmd")
			client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/indoor_basemap")
			#print(mqtt_username)
		except Exception as e:
			print(e)
	else:
		print("MQTT connected fail\n")
def on_message(client, userdata, message):
		try:
			topic = str(message.topic)
			print('MQTT: ' ,message.topic)
			topicArray = topic.split('/')
			droneSN = topicArray[2]
		
			#select vio mission
			if topicArray[3] == 'avilink' and topicArray[4] == 'fmu_cmd' and topicArray[5] == 'vio_mission_select' :
				print('===============================vio_mission_select:',message.payload)
				
				payload = message.payload.decode('utf-8')
				payload_info = json.loads(payload)
				pkg_type = payload_info["pkg_type"]
				pkg_id = payload_info["pkg_id"]
				try:
					if pkg_type == 'cmd' and pkg_id == 'vioSelectMission':	
						flightPath = payload_info["flightPath"]
						delayTime = payload_info["delay_time"]
						# print('flightPath :',flightPath)
						# print('delayTime: ',delayTime)

						script_path = '/home/avilon/indoor_gcs_python/onboard_send_mission.sh'
						# cmd = 'sh /home/avilon/auo_mission_commander/pub_auo_mission.sh auo_mission_demo'
						# print(cmd)
						code, out, err = run_command(['bash', script_path,flightPath])
						# print(return_code)
						

						if not err:
							print("Select Correct and avaliable mission")		
							ack = 1
						else:
							print("Error: ",err.decode("utf-8"))
							print("error code: wrong mission select")	
							ack = 0

						file_path = '/home/avilon/indoor_gcs_python/src/avilon_ground_control/scripts/missions/' + flightPath+".mission"
						print(file_path)
						contents = Path(file_path).read_text()
						print(contents)

						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"flightPath":flightPath,"content":contents,"ack":ack}
						respJson["error"] = "None" if not err else err.decode("utf-8")

						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
	  
					elif pkg_type == 'cmd' and pkg_id == 'LoadMissionFromMarker':	
						action="start"
						if "action" in payload_info:
							action = payload_info["action"]
						if action == "start":
							cmd = ['sudo','systemctl','start','mission_from_tag.service']		
						else:
							cmd = ['sudo','systemctl','stop','mission_from_tag.service']		
						code, out, err = run_command(cmd)
						if not err:
							print("updated tag mission loading service")		
							ack = 1
						else:
							print("Error: ",err.decode("utf-8"))
							ack = 0
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":ack}
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
						print(resTopic,"\n")
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
	  
					elif pkg_type == 'cmd' and pkg_id == 'vioTakeoffMission':

						script_path = '/home/avilon/indoor_gcs_python/onboard_send_takeoff.sh'
						cmd = ['bash', script_path]
						if "flightPath" in payload_info:
							flightPath = payload_info["flightPath"]
							if flightPath and len(flightPath)>0:
								cmd = ['bash', script_path,"--mission",flightPath]
						code, out, err = run_command(cmd)
						if not err:
							print("Published takeoff")		
							ack = 1
						else:
							print("Error: ",err.decode("utf-8"))
							print("error code: takeoff error")	
							ack = 0

						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":ack}
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)

					elif pkg_type == 'cmd' and pkg_id == 'vioReturnHome':	

						script_path = '/home/avilon/indoor_gcs_python/onboard_send_return_origin.sh'
						code, out, err = run_command(['bash', script_path])
						if not err:
							print("Published return home")		
							ack = 1
						else:
							print("Error: ",err.decode("utf-8"))
							print("error code: return home error")	
							ack = 0

						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":ack}
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
						print(resTopic,"\n")
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)						
					elif pkg_type == 'cmd' and pkg_id == 'vioEmergencyLand':	
						cmd = 'systemctl start auto_landing'
						print(cmd)
						return_code = os.system(cmd)
											
						if return_code == 0:
							print("Select Correct and avaliable mission")		
							ack = 1
						else:
							print("error code: wrong mission select")	
							ack = 0

						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":ack}
					
						# print(respJson)
			
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
						print(resTopic,"\n")
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
					elif pkg_type == 'cmd' and pkg_id == 'vioMissionList':
						filenames = missionLoader.GetListStr()
						device_unique_id = None
						if "device_unique_id" in payload_info:
							device_unique_id=payload_info["device_unique_id"]
						print("filenames:",filenames)
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"mission_list":filenames,"ack":1}
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
						print(resTopic)
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
					elif pkg_type == 'cmd' and pkg_id == 'vioMissionContent':
						file_name = payload_info["file_name"]

						device_unique_id = None
						if "device_unique_id" in payload_info:
							device_unique_id=payload_info["device_unique_id"]
						file_path = '/home/avilon/indoor_gcs_python/src/avilon_ground_control/scripts/missions/' + file_name+".mission"
						contents = Path(file_path).read_text()
						
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"file_name":file_name,"content":contents,"ack":1}
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
						print(resTopic)
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)		
	  
				except Exception as e:
					print("exception:" , e)
					ack = 0

					respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":ack}
					
					# print(respJson)
			
					respPayload = json.dumps(respJson)
					resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_select" % droneSN
					print(resTopic,"\n")
					client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)		
			#upload vio mission
			elif topicArray[3] == 'avilink' and topicArray[4] == 'fmu_cmd' and topicArray[5] == 'vio_mission_upload':
				try:
					print('vio_mission_upload:',message.payload)
					payload = message.payload.decode('utf-8')
					payload_info = json.loads(payload)
					pkg_type = payload_info["pkg_type"]
					pkg_id = payload_info["pkg_id"]
			
					flleName = payload_info["file_name"]

					if pkg_type == 'cmd' and pkg_id == 'vioUploadMission':	
						csv = payload_info["csv"]
						mission_str = BackEndCsv2MissionCsv(csv)
						print('flleName :',flleName)
						print('mission_str: ',mission_str)
					
						with open("/home/avilon/indoor_gcs_python/src/avilon_ground_control/scripts/missions/"+flleName+".mission", 'w') as file:
							file.write(mission_str)
						
						ack = 1
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"file_name":flleName,"csv":csv,"ack":ack}
			
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_upload" % droneSN
						print(resTopic,"\n")
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
					elif pkg_type == 'cmd' and pkg_id == 'vioRemoveMission':	
						print('vioRemoveMission:',flleName)
						ret = missionLoader.RemoveFile(flleName)
						ack = 1 if ret else 0
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"file_name":flleName,"ack":ack}
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_upload" % droneSN
						print(resTopic,"\n")
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
				except Exception as e:
					print(e)
					ack = 0

					respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":ack}
					
					print(respJson)
			
					respPayload = json.dumps(respJson)
					resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_upload" % droneSN
					print(resTopic,"\n")
					client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
			#rtab map
			elif topicArray[3] == 'avilink' and topicArray[4] == 'fmu_cmd' and topicArray[5] == 'rtab_map':
				try:
					print('rtab_map:',message.payload)
					payload = message.payload.decode('utf-8')
					payload_info = json.loads(payload)
					pkg_type = payload_info["pkg_type"]
					pkg_id = payload_info["pkg_id"]
					device_unique_id = None
					if "device_unique_id" in payload_info:
						device_unique_id=payload_info["device_unique_id"]	

					if pkg_type == 'cmd' and pkg_id == 'rtabMapList':
						filenames = map_config_loader.GetListStr()
						print(filenames)
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"map_list":filenames,"ack":1}
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id					
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN

						print(resTopic)
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
					elif pkg_type == 'cmd' and pkg_id == 'removeMap':
						file_name = payload_info["file_name"]
						print('Remove Map:',file_name)
						ret = map_config_loader.RemoveMap(file_name)
						ack = 1 if ret else 0
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"file_name":file_name,"ack":ack}
						print(respJson)
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN
						print(resTopic,"\n")
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
					elif pkg_type == 'cmd' and pkg_id == 'buildMap':
						#build map
						file_name = payload_info["file_name"]
						with open("/home/avilon/rtabmap_ws/services/cmd.setting","w") as f:
							f.write("-b {file_name}".format(file_name=file_name))
						######⭣⭣⭣⭣⭣⭣⭣change below code to start service
						cmd = 'source /home/avilon/rtabmap_ws/services/start_service.sh'
						print(cmd)
						return_code = os.system(cmd)
						######⭡⭡⭡⭡⭡⭡⭡
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":1}
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN
						print(resTopic)
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
					elif pkg_type == 'cmd' and pkg_id == 'stopBuild':
						#stop build map here
						######⭣⭣⭣⭣⭣⭣⭣ add stop service here
						cmd = 'source /home/avilon/rtabmap_ws/services/stop_service.sh'
						print(cmd)
						return_code = os.system(cmd)
						######⭡⭡⭡⭡⭡⭡⭡
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":1}
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN
						print(resTopic)
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
					elif pkg_type == 'cmd' and pkg_id == 'readMap':
						#read map
						print("Read map !")
						file_name = str(payload_info["file_name"])
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":1}
						try:
							with open("/home/avilon/rtabmap_ws/services/cmd.setting","w") as f:
								f.write("-r {file_name}".format(file_name=file_name))
						except:
							print("Fail to write rtabmap commad")
							respJson["ack"] = 0
							respJson["error"] = "Fail to setup command"

						if file_name in map_config_loader.GetRtabmapList():
							cmd = 'source /home/avilon/rtabmap_ws/services/start_service.sh'
							print(cmd)
							return_code = os.system(cmd)
						else:
							respJson["error"] = "Map database not found"
							respJson["ack"] = 0
						
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						print("respJson:",respJson)
						respPayload = json.dumps(respJson)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN
						print(resTopic)
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
					elif pkg_type == 'cmd' and pkg_id == 'load_tag':
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":0}
						config_data = None
						if "config_name" in payload_info:
							config_data = map_config_loader.GetMap(payload_info["config_name"])
						if config_data:
							respJson["config_name"] = payload_info["config_name"]
							respJson["config_data"] = config_data
							respJson["ack"] = 1
						else:
							respJson["error"] = map_config_loader.error
							respJson["ack"] = 0
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	
					elif pkg_type == 'cmd' and pkg_id == 'save_tag':
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":0}
						if "config_data" in payload_info and "config_name" in payload_info:
							if map_config_loader.SaveMap(payload_info["config_data"],payload_info["config_name"]):
								code, out, err = run_command(["bash","/home/avilon/tag_correction_ws/reload_tag_config.sh"])
								if err:
									print("Fail to reload tag config: ",out)
									respJson["error"] = "fail to reload config"
									respJson["ack"] = 0
								else:
									respJson["ack"] = 1
							else:
								respJson["error"] = map_config_loader.error
								respJson["ack"] = 0
							
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)	

				except Exception as e:
					print(e)
					ack = 0
					respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":ack}
					
					print(respJson)
			
					respPayload = json.dumps(respJson)
					resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/rtab_map" % droneSN
					print(resTopic,"\n")
					client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)						
			#fmc cmd (vio,vio_record,update_detect_result)
			elif topicArray[3] == 'avilink' and topicArray[4] == 'fmu_cmd' and topicArray[5] == 'fmc_cmd':
				try:
					print("\n\n")
					payload = message.payload.decode('utf-8')
					payload_info = json.loads(payload)
					pkg_type = payload_info["pkg_type"]
					pkg_id = payload_info["pkg_id"]
					#calibration jobs run for minutes: queued to their own thread, acked from there
					if pkg_type == 'cmd' and pkg_id in CALIBRATION_PKG_IDS:
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/fmc_cmd" % droneSN
						def calibration_reply(respJson, mq_client=client, topic=resTopic):
							print(respJson)
							mq_client.publish(topic = topic, payload = json.dumps(respJson), qos = 0, retain = False)
						calibration_jobs.submit(payload_info, calibration_reply)
						return
					action = payload_info["action"]
					odom_srv_arg_file_path = "/home/avilon/multi_vio_v2_ws/services/odom_argument.app_cmd"
					non_correction_mode = False
					if "enable_correction" in payload_info:
						non_correction_mode = payload_info["enable_correction"] != 1
					if pkg_type == 'cmd':
						cmd = []
						if pkg_id == "vio_cmd":
							if non_correction_mode:
								with open(odom_srv_arg_file_path,"w") as odom_arg_file:
									odom_arg_file.write("-dl")#non correction flag
							else:
								with open(odom_srv_arg_file_path,"w") as odom_arg_file:
									odom_arg_file.write("")#reset argument
							if action == 'VIO_START':
								cmd = ['bash', "/home/avilon/multi_vio_v2_ws/services/start_vio_service.sh"]
							elif action == "VIO_STOP":
								cmd = ['bash', "/home/avilon/multi_vio_v2_ws/services/stop_vio_service.sh"]
							elif action == "VIO_RESTART":
								cmd = ['bash', "/home/avilon/multi_vio_v2_ws/services/restart_vio_service.sh"]
							elif action == "VIO_RESTART_NON_CORRECTION":
								with open(odom_srv_arg_file_path,"w") as odom_arg_file:
									odom_arg_file.write("-dl")#VIO_RESTART_NON_CORRECTION
								cmd = ['bash', "/home/avilon/multi_vio_v2_ws/services/restart_vio_service.sh"]
						elif pkg_id == "vio_record_cmd":
							if action == 'VIO_RECORD_START':
								cmd = ['systemctl', "start","bag_debug.service"]
							elif action == "VIO_RECORD_STOP":
								cmd = ['systemctl', "stop","bag_debug.service"]
						#imu_calib is a GROUND-ONLY service: not part of the flight stack, its unit is
						#Restart=no and disabled by design, and it holds an MQTT connection plus an IMU
						#subscription for as long as it runs. Stop it after a calibration session
						#instead of leaving it up.
						#Deliberately NOT the ROS verb calibrate_imu_live (ros_services_manager): that
						#verb also swaps avicon_ros_bridge for avicon_ros_bridge_remote, which only
						#exists so a workstation can reach /avicon_ins/imu for the desktop GUI live
						#orientation view. The tablet does not need it, and calibrate_imu_live_stop
						#leaves the aircraft on the remote bridge with deploy as the only way back.
						#Touching the one unit leaves the aircraft as it was found.
						elif pkg_id == "imu_calib_cmd":
							if action == "IMU_CALIB_START":
								cmd = ['systemctl', "start", "imu_calib.service"]
							elif action == "IMU_CALIB_STOP":
								cmd = ['systemctl', "stop", "imu_calib.service"]
							else:
								print("[Warn] Unknown action: ", action)
						elif pkg_id == "update_detect_result":	
							if action == "start":
								cmd = ['systemctl', "start","wms_upload_srv.service"]
							elif action == "stop":
								cmd = ['systemctl', "stop","wms_upload_srv.service"]
							else:
								print("[Warn] Unknown action: ",action)
						elif pkg_id == "camera_cmd":	
							if action == "camera_capture":
								cmd = ['bash', "/home/avilon/multi_vio_v2_ws/services/pub_cam_capture.sh"]
						elif pkg_id == 'rtk_cmd':
							if action == "RTK_START":
								with open('/home/avilon/fmc_rpi_scripts/rtk_correction/rtk_config', 'w') as file:
									lines = [payload_info["lat"],"\n",payload_info["lon"],"\n",payload_info["user_name"],"\n",payload_info["pwd"],"\n",payload_info["caster"],"\n",payload_info["port"],"\n",payload_info["mount_point"],"\n"]
									file.writelines(lines)
								cmd = ["bash", "-c","systemctl restart ntrip_client.service && systemctl stop rtk_rover_correction.service"]
							elif action == "RTK_STOP":	
								cmd = ["bash", "-c","systemctl stop ntrip_client.service && systemctl stop rtk_rover_correction.service"]
							elif action == "RTK_BASE_START":
								with open('/home/avilon/fmc_rpi_scripts/rtk_correction/rtk_config', 'w') as file:
									lines = [payload_info["lat"],"\n",payload_info["lon"],"\n",payload_info["user_name"],"\n",payload_info["pwd"],"\n",payload_info["caster"],"\n",payload_info["port"],"\n",payload_info["mount_point"],"\n",payload_info["server"],"\n",payload_info["rtkSerial"],"\n"]
									file.writelines(lines)
								cmd = ["bash", "-c","systemctl stop ntrip_client.service && systemctl restart rtk_rover_correction.service"]
							elif action == "RTK_BASE_STOP":
								cmd = ["bash", "-c","systemctl stop ntrip_client.service && systemctl stop rtk_rover_correction.service"]
						print("FMC CMD:",cmd)
						code, out, err = run_command(cmd)
						respJson = {"pkg_type":"res","pkg_id":pkg_id,"action":action,"timestamp":get_utc_time(),"ack":1}
						respPayload = json.dumps(respJson)
						print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/fmc_cmd" % droneSN
						print("resp topic:",resTopic)
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)															
				except Exception as e:
					print(e)
					respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"ack":0}
					
					print(respJson)
			
					respPayload = json.dumps(respJson)
					resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/fmc_cmd" % droneSN
					print(resTopic,"\n")
					client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)		
			#indoor basemap
			elif topicArray[3] == 'avilink' and topicArray[4] == 'fmu_cmd' and topicArray[5] == 'indoor_basemap':
				try:
					payload = message.payload.decode('utf-8')
					payload_info = json.loads(payload)
					pkg_type = payload_info["pkg_type"]
					pkg_id = payload_info["pkg_id"]	
					device_unique_id = None
					if "device_unique_id" in payload_info:
						device_unique_id=payload_info["device_unique_id"]			
					base64_string = ""
					ack = 0
					if pkg_type == 'cmd':
						if indoor2Dconfig.image_path is None or indoor2Dconfig.map_config is None:
							print("Bad indoor configuration.Ignore command.")
							return
						with open(indoor2Dconfig.image_path, 'rb') as image_file:
							base64_bytes = base64.b64encode(image_file.read())
							#print(base64_bytes)
							base64_string = base64_bytes.decode()
							#print(base64_string)
							ack = 1
						respJson = {"pkg_type":"res","pkg_id":"indoor_basemap","timestamp":get_utc_time(),"image":base64_string,"ack":ack}
						respJson["map_config"] = indoor2Dconfig.map_config
						if device_unique_id:
							respJson["device_unique_id"]=device_unique_id
						respPayload = json.dumps(respJson)
						#print(respPayload)
						resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/indoor_basemap" % droneSN
						client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False) 
				except Exception as e:
					print(e)
					respJson = {"pkg_type":"res","pkg_id":"indoor_basemap","timestamp":get_utc_time(),"image":"","ack":0}
					
					print(respJson)
			
					respPayload = json.dumps(respJson)
					resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/indoor_basemap" % droneSN
					print(resTopic,"\n")
					client.publish("resp topic:",topic = resTopic, payload = respPayload , qos = 0, retain = False)		
		except Exception as e:
			print(e)

def on_subscribe(client, userdata, mid, granted_qos):
		print("on_subcribe() : ", client,userdata,mid,granted_qos)

mqtt_username = 'avicon'+data['fc_info']['displayserial36']
pw = data['fc_info']['coreserial36']

def publish_calibration_status(suffix, payload):
	# depth_calibration_status / calibration_status, on every broker like system_info
	topic = "Security/%s/mqtt_server/avilink/fmu_cmd/%s" % (mqtt_username, suffix)
	status_payload = json.dumps(payload)
	print(suffix, status_payload)
	for mq_client in mqtt_clients:
		mq_client.publish(topic = topic, payload = status_payload, qos = 0, retain = False)

calibration_jobs = CalibrationJobs(publish_calibration_status, timestamp=get_utc_time)
calibration_jobs.start()

SYSTEM_CA = "/usr/lib/ssl/certs/ca-certificates.crt"

def set_tls(mq_client, broker_cfg):
	# Trust is declared per broker in config.yaml, never inferred from the host
	# being an IP or a name: a local server may be reached by IP or mDNS and
	# still ship its own CA. Mirrors fmu-core/cmd/rb5/tls.go NewTLSConfig().
	host = broker_cfg.get('host')
	if broker_cfg.get('self_sign_certificate'):
		ca_path = broker_cfg.get('self_sign_certificate_path')
		if ca_path and os.path.isfile(ca_path):
			mq_client.tls_set(ca_path)
			print('[tls %s] self-signed cert loaded from %s' % (host, ca_path))
		else:
			# fmu-core falls back to an empty CA pool here and connects anyway
			# because it sets InsecureSkipVerify; CERT_NONE is the paho equivalent.
			mq_client.tls_set(cert_reqs=ssl.CERT_NONE)
			print('[tls %s] no usable CA at %r, verification disabled' % (host, ca_path))
		mq_client.tls_insecure_set(True)
	else:
		mq_client.tls_set(SYSTEM_CA)
		print('[tls %s] public CAs (system trust store)' % host)

server1 = data['mqtt']['host']
port1 = data['mqtt']['port']
print(server1,port1,mqtt_username,pw)
# start mqtt service
client = mqtt.Client(mqtt_username+"vio_mission_upload")
client.username_pw_set(username=mqtt_username,password=pw)
set_tls(client, data['mqtt'])

client.on_message = on_message        #attach function to callback
client.on_connect = on_connect
client.on_subscribe = on_subscribe
print("Connecting to avilon_server")
# connect in background with auto-retry, so an unreachable broker
# does not block or kill the other one
client.reconnect_delay_set(min_delay=1, max_delay=30)
client.connect_async(server1, int(port1), keepalive=10)

# client.loop_forever()
client.loop_start()

mqtt_clients = [client]

# second mqtt service: broker from config.yaml mqtt2, skipped when absent, disabled or same as server1
client2 = None
mqtt2_config = data.get('mqtt2') or {}
server2 = mqtt2_config.get('host')
port2 = mqtt2_config.get('port', port1)
if server2 and server2 != server1 and mqtt2_config.get('enable', True):
	client2 = mqtt.Client(mqtt_username+"vio_mission_upload_2")
	client2.username_pw_set(username=mqtt_username,password=pw)
	set_tls(client2, mqtt2_config)

	client2.on_message = on_message
	client2.on_connect = on_connect
	client2.on_subscribe = on_subscribe
	try:
		print(server2,port2,mqtt_username,pw)
		client2.reconnect_delay_set(min_delay=1, max_delay=30)
		client2.connect_async(server2, int(port2), keepalive=10)
		client2.loop_start()
		mqtt_clients.append(client2)
	except Exception as e:
		print('mqtt2 broker connection failed: ', e)
		client2 = None


system_info_topic = "Security/%s/mqtt_server/avilink/fmu_cmd/system_info" % mqtt_username
print("system_info_topic: ",system_info_topic)
wms_status_topic = "Security/%s/mqtt_server/avilink/fmu_cmd/upload_status" % mqtt_username
print("wms_status_topic: ",wms_status_topic)
misison_from_tag_status_topic = "Security/%s/mqtt_server/avilink/fmu_cmd/loading_mission_status" % mqtt_username
print("misison_from_tag_status_topic: ",misison_from_tag_status_topic)

timer_1hz = time.time()
timer_5hz = time.time()
while True:
	time_now = time.time()
	
	if time_now-timer_1hz>=1.0:
		system_info_json_data = GetDiskFreeSpaceInfo("/")
		capabilities = GetCapabilities()
		if capabilities is not None:
			system_info_json_data["capabilities"] = capabilities
		print("system_info:",system_info_json_data)
		system_info_payload = json.dumps(system_info_json_data)
		for mq_client in mqtt_clients:
			mq_client.publish(topic = system_info_topic, payload = system_info_payload , qos = 0, retain = False)
		timer_1hz = time.time()
  
		wms_status = GetWmsUploadStatus("/home/avilon/warehouse_management_backend/status.json")
		if wms_status is not None:
			wms_status_data = {"wms_upload_status": wms_status}
			print("pub upload status:", wms_status_data)
			wms_status_payload = json.dumps(wms_status_data)
			for mq_client in mqtt_clients:
				mq_client.publish(topic = wms_status_topic, payload = wms_status_payload , qos = 0, retain = False)
	
	if time_now-timer_5hz > 0.2:
		mission_loader_status = GetTagMissionLoaderStatus("/tmp/tag_mission_loader_status.json")
		if mission_loader_status is not None:
			last_update_time = mission_loader_status["last_update_time"]
			if time_now-last_update_time<2:
				status_data = {"mission_loader_status": mission_loader_status}
				print("mission_loader_status:", status_data)
				status_payload = json.dumps(status_data)
				for mq_client in mqtt_clients:
					mq_client.publish(topic = misison_from_tag_status_topic, payload = status_payload , qos = 0, retain = False)
   
		timer_5hz = time.time()
  
	time.sleep(0.05)
 
# test = {
#     "pkg_type": "cmd",
#     "pkg_id": "vioUploadMission",
#     "timestamp": 0,
#     "file_name": "mMission",
#     "csv": "0,0,0.5,0,2,0\n0,0,1,0,1,0\n0,0,1.5,0,1,0\n0,0,2,0,1,0\n0,0,2.5,0,1,0\n0,0,3,0,1,0\n1,0,3,0,1,0\n2,0,3,0,1,0\n3,0,3,0,1,0\n4,0,3,0,1,0\n5,0,3,0,20,1\n6,0,3,0,1,0\n7,0,3,0,1,0\n8,0,3,0,1,0\n9,0,3,0,1,0\n10,0,3,0,20,1\n10,0,3,90,1,0\n10,1,3,90,1,0\n10,2,3,90,1,0\n10,3,3,90,1,0\n10,4,3,90,1,0\n10,5,3,90,20,1\n10,5,3,180,1,0\n9,5,3,180,1,0\n8,5,3,180,1,0\n7,5,3,180,1,0\n6,5,3,180,1,0\n5,5,3,180,20,1\n4,5,3,180,1,0\n3,5,3,180,1,0\n2,5,3,180,1,0\n1,5,3,180,1,0\n0,5,3,180,20,1\n0,5,3,270,1,0\n0,4,3,270,1,0\n0,3,3,270,1,0\n0,2,3,270,1,0\n0,1,3,270,1,0\n0,0,3,270,1,0\n0,0,3,0,1,0\n0,0,2.5,0,1,0\n0,0,2,0,1,0\n0,0,1.5,0,1,0\n0,0,1,0,1,0\n0,0,0.5,0,1,0\n0,0,0,0,1,0",
#     "ack": 0
# }
# test = {
#     "pkg_type": "cmd",
#     "pkg_id": "vioSelectMission",
#     "timestamp": 0,
#     "flightPath": "mMission",
#      "delay_time": 0
# }
# json_string = json.dumps(test, indent=4)  # You can adjust the indentation level

# print(json_string)
# def runtime(client):

# 	while True:
# 		# print(mqtt_username)            
# 		# client.publish(topic="Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/vio_mission_select", payload=json_string, qos=0, retain=False)
# 		time.sleep(5)

# runtime(client)
