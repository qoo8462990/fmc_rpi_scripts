import paho.mqtt.client as mqtt

import datetime
import pytz

import json


broker = ""
port = 8883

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
		#print("MQTT connect OK")
		try:
			client.subscribe("Security/mqtt_server/+/avilink/fmu_cmd/vio_mission_upload")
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
	
		if topicArray[3] == 'avilink' and topicArray[4] == 'fmu_cmd' and topicArray[5] == 'vio_mission_upload' :
			
			payload = message.payload.decode('utf-8')
			payload_info = json.loads(payload)
			pkg_type = payload_info["pkg_type"]
			pkg_id = payload_info["pkg_id"]
		
			flightPath = payload_info["flightPath"]
			delayTime = payload_info["delay_time"]

			if pkg_type == 'cmd' and pkg_id == 'vioUploadMission':	
				print('flightPath :',flightPath)
				print('delayTime: ',delayTime)

				#do action here  ...
				#successful ack = 1, failed ack = 0;
				ack = 1

				respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"flightPath":flightPath,"delay_time":delayTime,"ack":ack}
				
				print(respJson)
		
				respPayload = json.dumps(respJson)
				resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_upload" % droneSN
				print(resTopic,"\n")
				client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
	except Exception as e:
		print(e)
def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)		
def run():
	broker = get_Host_name_IP()
	print("broker : ", broker)

	client = mqtt.Client("vioMissionUpload")     #create new instance
	client.username_pw_set(username = "dronenet_admin", password = "dronenet_admin")
	client.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")

	client.on_message = on_message        #attach function to callback
	client.on_connect = on_connect
	#client.on_subscribe = on_subscribe

	print("Connecting to avilon_server")
	client.connect(broker, port, keepalive=10)

	client.loop_forever()

if __name__ == '__main__':
    run()
