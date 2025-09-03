import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import json
import random
import ssl
import yaml
from datetime import datetime
import avilink_lib.avilink
import avilink_lib.waypoint


# avilon server MQTT declaration
# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
	data = yaml.safe_load(file)


uav_serial = 'avicon'+data['fc_info']['displayserial36']

broker_address = data['mqtt']['host']
port = data['mqtt']['port']

device_name = "dronenet_admin"
base36pw = "dronenet_admin"

def is_internet_on():
	try:
		urllib.request.urlopen("http://www.google.com")
		return True
	except:
		return False

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)   
def current_milli_time():
    return round(time.time() * 1000)
def on_message(client1, userdata, message):
	print(  message.topic, message.payload)
	
	# print(datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3], "message received: ",  message.topic, binascii.hexlify(message.payload))
	
def on_connect(client, userdata, flags, rc):
	print(rc)
	if rc == 0:
		print("connected ok")
	else:
		print("connected fail")

	print("\nSuccessfully Log on as an mqtt_server_avilink\n")



client1 = mqtt.Client(device_name)
client1.username_pw_set(username=device_name,password=base36pw)
client1.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
client1.tls_insecure_set(True)


client1.on_message = on_message
client1.on_connect = on_connect
client1.on_subscribe = on_subscribe

import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import json
import random
import ssl
from datetime import datetime

broker_address = "dronenet-tw-2.avilon.io"
port = 8883
device_name = "dronenet_admin"
base36pw = "dronenet_admin"

def is_internet_on():
	try:
		urllib.request.urlopen("http://www.google.com")
		return True
	except:
		return False

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)   
def current_milli_time():
    return round(time.time() * 1000)
def on_message(client1, userdata, message):
	print(  message.topic, message.payload)
	
	# print(datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3], "message received: ",  message.topic, binascii.hexlify(message.payload))
	
def on_connect(client, userdata, flags, rc):
	print(rc)
	if rc == 0:
		print("connected ok")
	else:
		print("connected fail")

	print("\nSuccessfully Log on as an mqtt_server_avilink\n")



client1 = mqtt.Client(device_name)
client1.username_pw_set(username=device_name,password=base36pw)
client1.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
client1.tls_insecure_set(True)


client1.on_message = on_message
client1.on_connect = on_connect
client1.on_subscribe = on_subscribe


try:
    print(broker_address,port)
    client1.connect(broker_address, port) #connect to broker
except:
    time.sleep(10)
    print('connection failed')

# Example API Page9  (From ADAT Server)
# Example API Page12 (From Orin)
server_mission_json_str = '''
{
  "timestamp": 1715749001.500,
  "task": "Auto_Start",
  "mission": [
    { "waypoint": 1, "lat": 23.123456, "lon": 120.987654, "alt": 125.2, "ang": 10, "flight_speed": 4, "loiter_time": 3 },
    { "waypoint": 2, "lat": 23.223456, "lon": 120.187654, "alt": 50.0, "ang": 10, "flight_speed": 4, "loiter_time": 3 },
    { "waypoint": 3, "lat": 23.323456, "lon": 120.687654, "alt": 21.4, "ang": 30, "flight_speed": 4, "loiter_time": 3 }
  ]
}
'''
# Example API Page13 (From Orin)
server_taptogo_json_str = '''
{
  "timestamp": 1715749001.500,
  "task": "process",
  "mission": [
    { "waypoint": 1, "lat": 23.123456, "lon": 120.987654, "alt": 25.2, "ang": 10, "flight_speed": 4, "loiter_time": 3 }
  ]
}
'''

# Example API Page14
server_mission_stop = '''
{  "timestamp": 1715749001.500, 
   "task": "process_stop"
}
'''

# Example API Page15
server_arming = '''
{  "timestamp": 1715749001.500, 
   "task": "arming"
}
'''

# Example API Page15
server_takeoff = '''
{  "timestamp": 1715749001.500, 
   "task": "takeoff"
}
'''

# Example API Page18
server_return_home = '''
{  "timestamp": 1715749001.500, 
   "task": "auto_RTL"
}
'''

ret = client1.publish(topic="Security/mqtt_server/"+uav_serial+"/avilink/data/telemetry/api/mission", payload=server_mission_json_str, qos=0, retain=False)
print('publish:',uav_serial, server_mission_json_str)

# avi = avilink_lib.avilink.Monitor()
# packet = avilink_lib.avilink.AviLinkPacket()

# send_buff,length = avi.pack_takeoff_landing_control(0, 1, 0, 0)
# hex_str = bytes(send_buff).hex().upper()
# print("Arming: ", hex_str)

client1.loop_stop()

