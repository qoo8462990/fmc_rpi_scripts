import json
import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import os
import sys
import pytz
import datetime
import socket
import crcmod
import avilink_lib.avilink
import avilink_lib.waypoint
import serial

# Example API Page9  (From ADAT Server)
# Example API Page12 (From Orin)
orin_mission_json_str = '''
{
  "timestamp": 1715749001.500,
  "task": "Auto_Start",
  "mission": [
    { "waypoint": 1, "lat": 23.123456, "lon": 120.987654, "alt": 25.2, "ang": 10, "flight_speed": 4, "loiter_time": 3 },
    { "waypoint": 2, "lat": 23.223456, "lon": 120.187654, "alt": 50.0, "ang": 10, "flight_speed": 4, "loiter_time": 3 },
    { "waypoint": 3, "lat": 23.323456, "lon": 120.687654, "alt": 21.4, "ang": 30, "flight_speed": 4, "loiter_time": 3 }
  ]
}
'''

# Example API Page13 (From Orin)
orin_taptogo_json_str = '''
{
  "timestamp": 1715749001.500,
  "task": "process",
  "mission": [
    { "waypoint": 1, "lat": 23.123456, "lon": 120.987654, "alt": 25.2, "ang": 10, "flight_speed": 4, "loiter_time": 3 }
  ]
}
'''

# Example API Page14
orin_mission_stop = '''
{  "timestamp": 1715749001.500, 
   "task": "process_stop"
}
'''

# Example API Page15
orin_arming = '''
{  "timestamp": 1715749001.500, 
   "task": "arming"
}
'''

# Example API Page15
orin_takeoff = '''
{  "timestamp": 1715749001.500, 
   "task": "takeoff"
}
'''

# Example API Page18
orin_return_home = '''
{  "timestamp": 1715749001.500, 
   "task": "auto_RTL"
}
'''

def decode_api_json(json_str):
	print('Start Decode API Json')

	# simlulate data
	data = json.loads(json_str)

	task = data.get("task", "")

	port_value = '/dev/FT_PORTC'
	avi = avilink_lib.avilink.Monitor()
	packet = avilink_lib.avilink.AviLinkPacket()


	if task == "process_stop":
		print("mission pause")

		# MISSION_PAUSE = 0;
		# MISSION_START = 1;
		# MISSION_RELOAD = 2;
		# MISSION_CANCEL = 3;
		# MISSION_GOTO_POINT = 4
		# MISSION_RESUME = 5;
		
		# stop tap to go
		send_buff1,length = avi.pack_tap_to_go_set_point(0, 0, 0, 0, 0, 0, 0, 0)
		# stop wp
		send_buff2,length = avi.pack_mission_control(0, 0)

		send_buff = send_buff1 + send_buff2

		# Convert to hex string
		hex_str = bytes(send_buff).hex().upper()
		print("process_stop: ", hex_str)
		
		with serial.Serial(port_value, 460800) as ser:
			ser.write(send_buff)

	elif task == "arming":
		print("api task arming")
		# TAKEOFF_LANDING_CTRL_DISARM = 0,
		# TAKEOFF_LANDING_CTRL_ARMING,
		# TAKEOFF_LANDING_CTRL_TAKEOFF,
		# TAKEOFF_LANDING_CTRL_GOHOME, // tirgger SMART GOHOME
		# TAKEOFF_LANDING_CTRL_GATE_OPEN_TAKE_OFF, 
		# TAKEOFF_LANDING_CTRL_GATE_OPEN_LANDING, 
		# TAKEOFF_LANDING_CTRL_GATE_CLOSE_AFTER_TAKE_OFF, 
		# TAKEOFF_LANDING_CTRL_GATE_CLOSE_AFTER_LANDING, 
		# TAKEOFF_LANDING_CTRL_GATE_EMERGENCY_STOP, 
		# TAKEOFF_LANDING_CTRL_LANDING_STOP,  
		# TAKEOFF_LANDING_CTRL_LANDING_START, 
		# TAKEOFF_LANDING_CTRL_LANDING_DECENDING, 
		# TAKEOFF_LANDING_CTRL_FORCE_DISARM,
		# TAKEOFF_LANDING_CTRL_FORCE_ARM,
		send_buff,length = avi.pack_takeoff_landing_control(0, 1, 0, 0)
		hex_str = bytes(send_buff).hex().upper()
		print("Arming: ", hex_str)
		with serial.Serial(port_value, 460800) as ser:
			ser.write(send_buff)

	elif task == "takeoff":
		print("api task auto takeoff")
		# set avicon to takeoff mode
		send_buff1,length = avi.pack_set_flight_mode(13, 0)
		# takeoff landing controller TAKEOFF
		send_buff2,length = avi.pack_takeoff_landing_control(0, 2, 0, 0)

		send_buff = send_buff1 + send_buff2
		
		with serial.Serial(port_value, 460800) as ser:
			ser.write(send_buff)


	elif task == "auto_RTL":
		print("api task auto return")
		# typedef enum {
		# 		FC_RateMode = 0,
		# 		FC_RateSafeMode,
		# 		FC_AttitudeMode,
		# 		FC_AltitudeMode,
		# 		FC_GPSRateMode,
		# 		FC_GPSWaypointMode,
		# 		FC_GPSPOIMode,
		# 		FC_GPSWP_ABMode,
		# 		FC_GoHomeMode,
		# 		FC_SmartGoHomeMode,
		# 		FC_FailSafeMode,
		# 		FC_SettingMode,
		# 		FC_CalibrationMode,
		# 		FC_TakeoffMode,
		# 		FC_LandingMode,
		# 		FC_GPSTapToGoMode,
		# 		FC_VisionAiding,
		# 		FC_VisionTapToGoMode,
		# 		FC_AutoResume,
		# 		FC_PrecisionManualGPS,
		# 		FC_CNCInspect,
		# 		FC_SentryMode,
		# 		FC_VisionOFMode
		# }FCFlightMode;
		send_buff1,length = avi.pack_set_flight_mode(14, 0)
		# takeoff landing controller TAKEOFF
		send_buff2,length = avi.pack_takeoff_landing_control(0, 3, 0, 0)
		
		send_buff = send_buff1 + send_buff2

		with serial.Serial(port_value, 460800) as ser:
			ser.write(send_buff)
	elif task == "process":
		print("api task tap to go")
		# Get the first mission
		mission = data["mission"][0]

		# Extract values
		lat = int(mission["lat"] * 10000000)
		lon = int(mission["lon"] * 10000000)
		alt = mission["alt"]
		ang = mission["ang"]
		flight_speed = mission["flight_speed"]
		loiter_time = mission["loiter_time"]
		# print(lat,lon,alt,ang,flight_speed)

		# 	TAP_TO_GO_STATUS_STOP = 0,
		# 	TAP_TO_GO_STATUS_TRACKING,
		# 	TAP_TO_GO_STATUS_CHANGE_POS,
		# 	TAP_TO_GO_STATUS_CHANGE_HEADING,
		# 	TAP_TO_GO_STATUS_CHANGE_HEIGHT,
		# 	TAP_TO_GO_STATUS_CHANGE_SPEED,
		# 	TAP_TO_GO_STATUS_ARRIVED,
		send_buff,length = avi.pack_tap_to_go_set_point(lat, lon, ang, alt, flight_speed, 1, 0, 0)

		# Convert to hex string
		hex_str = bytes(send_buff).hex().upper()
		print("Process: ", hex_str)

		with serial.Serial(port_value, 460800) as ser:
			ser.write(send_buff)


	elif task == "Auto_Start":
		print("mission start with list")
		
		# Process mission
		if "mission" in data and isinstance(data["mission"], list) and len(data["mission"]) > 0:
			if len(data["mission"]) > 0:
				waypoints = []
				for wp in data["mission"]:
					waypoints.append(avilink_lib.waypoint.WaypointContent(
						lat=wp["lat"],
						lon=wp["lon"],
						flight_height=wp["alt"],     # alt → flight_height
						heading=wp["ang"],           # ang → heading
						flight_speed=wp["flight_speed"],
						loiter_time=wp["loiter_time"]
					))

				# # verification
				# for i, wp in enumerate(waypoints):
				# 	print(f"Waypoint {i+1}: lat={wp.lat}, lon={wp.lon}, height={wp.flight_height}, heading={wp.heading}, speed={wp.flight_speed}")

				# example upload mission
				with serial.Serial(port_value, 460800) as ser:
					avilink_lib.waypoint.upload_waypoint(ser, waypoints)
				time.sleep(0.5)

				send_buff,length = avi.pack_set_flight_mode(5, 0)
				with serial.Serial(port_value, 460800) as ser:
					ser.write(send_buff)
				
		else:
			print("mission not exsit and empty")

		send_buff,length = avi.pack_mission_control(0, 1)
		with serial.Serial(port_value, 460800) as ser:
			ser.write(send_buff)
			
	else:
		print("unknown mission type")
		task = 'unknown'
	
	return task

# decode_api_json(orin_taptogo_json_str)