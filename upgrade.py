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
import yaml

# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)

# Access the value on line 11 (/dev/ttyUSB1)
port_value = data['fc_info']['port']

# config = configparser.ConfigParser()
# config.read('/home/avilon/fmc_rpi_scripts/config.ini')
# config['server']['dronenet']

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

def on_unsubscribe(client, userdata, mid, granted_qos):
    print("unsubcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')  

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')    

def on_message(client, userdata, message):

    topic_sub = str(message.topic)
    topic_info = topic_sub.split('/', 10)

    server_topic = '/'.join([topic_info[0], topic_info[1], topic_info[2]])
    # print('MQTT: ' , topic_sub,binascii.hexlify(message.payload))

    if server_topic == 'Security/system_info/time':
        client.server_latency = base.get_utc_time()-int(message.payload)
        client.server_alive = True

        # print('Server Time: ', int(message.payload) , 'Client Time: ',base.get_utc_time(), 'Latency: ', client.server_latency)
        return
    
   
    # FMU Commander
    if message.topic == 'Security/mqtt_server/'+mqtt_username+'/avilink/fmu_cmd/upgrade':
        print('MQTT: ' , message.payload)
        payload = message.payload.decode('utf-8')
        payload_info = json.loads(payload)
		
        pkg_type = payload_info["pkg_type"]
        pkg_id = payload_info["pkg_id"]

        if pkg_id == 'aviconUpgrade':
            timestamp = payload_info["timestamp"]
            upgrade_port = payload_info["upgrade_port"]
            upgrade_group = payload_info["upgrade_group"]
            upgrade_file = payload_info["upgrade_file"]

            cmd = '/home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/avicon_upgrade.py -t '+ port_value +' -g '+ upgrade_group + ' -f ' +upgrade_file
            print(cmd)
            os.system(cmd)

def on_disconnect(client, userdata, rc):
    print("disconnecting reason  "  +str(rc))
def on_connect(client, userdata, flags, rc):
    client.subscribe("Security/system_info/time")
    client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/upgrade/#")


mqtt_username = 'avicon'+data['fc_info']['displayserial36']
pw = data['fc_info']['coreserial36']

# start mqtt service
mqtt_client1 = mqtt.Client(mqtt_username+"_avicon_upgrade")
mqtt_client1.username_pw_set(username=mqtt_username,password=pw)
mqtt_client1.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
# mqtt_client1.tls_set(ca_certs='/home/avilon/server.crt')
# mqtt_client1.tls_insecure_set(True)
mqtt_client1.on_message = on_message
mqtt_client1.on_connect = on_connect
mqtt_client1.on_disconnect = on_disconnect
mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.on_unsubscribe = on_unsubscribe
try:
    server = data['mqtt']['host']
    port = data['mqtt']['port']
    print(server,port,mqtt_username,pw)
    mqtt_client1.connect(server, int(port)) #connect to broker
except:
    time.sleep(10)
    exit()
    print('connection failed')

mqtt_client1.loop_start()
mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0 
mqtt_client1.tic = 0
mqtt_client1.toc = 0 

mqtt_client1.num_of_bytes = 0
mqtt_client1.rx_buffer = bytearray()

mqtt_client1.tic = base.get_utc_time()
print('Starting rounting fcu -> server')

def runtime(client):

    while True:
        time.sleep(1)
        # print(mqtt_username)            
        # client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/fmu_resp/upgrade", payload="1234444", qos=0, retain=False)

runtime(mqtt_client1)




                        

