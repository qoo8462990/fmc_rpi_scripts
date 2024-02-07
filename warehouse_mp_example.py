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
import configparser
import io
import shutil
from pathlib import Path
from os import walk
import yaml

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

def get_utc_time():
		return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)
######################################################################################

def on_connect(client, userdata, flags, rc):
	if rc == 0: 
		try:
			client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/warehouse_mp/#")
			print(mqtt_username)
		except Exception as e:
			print(e)
	else:
		print("MQTT connected fail\n")

def on_message(client, userdata, message):
	topic = str(message.topic)
	print('MQTT: ' ,message.topic, message.payload)
		
def on_subscribe(client, userdata, mid, granted_qos):
		print("subcribe : ", client,userdata,mid,granted_qos)



# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)


mqtt_username = 'avicon'+data['fc_info']['displayserial36']
pw = data['fc_info']['coreserial36']

server = data['mqtt']['host']
port = data['mqtt']['port']

print(server,port,mqtt_username,pw)
# start mqtt service
client = mqtt.Client(mqtt_username+"_warehouse_example")
client.username_pw_set(username=mqtt_username,password=pw)
client.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
#client.tls_set(ca_certs='/home/avilon/server.crt')
#client.tls_insecure_set(True)
client.on_message = on_message        #attach function to callback
client.on_connect = on_connect
client.on_subscribe = on_subscribe
client.connect(server, int(port), keepalive=10)

client.loop_start()

def runtime(client):

	while True:
		# print(mqtt_username)            
		# client.publish(topic="Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/vio_mission_select", payload=json_string, qos=0, retain=False)
		time.sleep(5)

runtime(client)
