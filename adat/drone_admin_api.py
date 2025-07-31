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

client1.subscribe("Security/mqtt_server/avicon3XCJY0WUB2H/avilink/data/telemetry/api/#")
client1.loop_start()




adat_server_cmd = '''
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

ret = client1.publish(topic="Security/mqtt_server/avicon3XCJY0WUB2H/avilink/data/telemetry/api/mission", payload=adat_server_cmd, qos=0, retain=False)
print('publish:', adat_server_cmd)

client1.loop_stop()


