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
packet = avilink.AviLinkPacket()
avi = avilink.Monitor()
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
                # cmd = 'sh /home/avilon/auo_mission_commander/pub_auo_mission.sh ' + str(flightPath)
                cmd = 'sh /home/avilon/auo_mission_commander/pub_auo_mission.sh 1mtakeoff' 
                print(cmd)
                os.system(cmd)
                #do action here  ...
                #successful ack = 1, failed ack = 0;
                ack = 1
                respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"flightPath":flightPath,"delay_time":delayTime,"ack":ack}
                print(respJson)
                respPayload = json.dumps(respJson)
                resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_upload" % droneSN
                print(resTopic,"\n")
                client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
                # call function for vio publish here
    except Exception as e:
        ack = 0
        respJson = {"pkg_type":"res","pkg_id":pkg_id,"timestamp":get_utc_time(),"flightPath":flightPath,"delay_time":delayTime,"ack":ack}
        print(respJson)
        respPayload = json.dumps(respJson)
        resTopic = "Security/%s/mqtt_server/avilink/fmu_cmd/vio_mission_upload" % droneSN
        print(resTopic,"\n")
        client.publish(topic = resTopic, payload = respPayload , qos = 0, retain = False)
        print(e)
def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)
config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')
config['server']['dronenet']
mqtt_username = 'avicon'+config['fc_info']['displaySerial36']
pw = config['fc_info']['coreSerial36']
server = config['server']['dronenet']
port = config['server'].getint('dronenet-port')
print(server,port)
client = mqtt.Client("vioMissionUpload")     #create new instance
client.username_pw_set(username = "dronenet_admin", password = "dronenet_admin")
client.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
client.on_message = on_message        #attach function to callback
client.on_connect = on_connect
client.on_subscribe = on_subscribe
print("Connecting to avilon_server")
client.connect(server, port, keepalive=10)

client.loop_start()

while True:
    time.sleep(1)
    # client.publish(topic = "Security/avicon45NVPGRMM4C/mqtt_server/avilink/fmu_cmd/vio_mission_upload", payload = "{'pkg_type': 'res', 'pkg_id': 'vioUploadMission', 'timestamp': 16892354584301, 'flightPath': '1', 'delay_time': '0', 'ack': 1}" , qos = 0, retain = False)
    print("test")
