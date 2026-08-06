"""DEPRECATED (2026-07-30) -- not deployed.

`fmu_control.service` is commented out of `service/deploy.sh:18-23`, and
`shell/run_concurrent.sh:9` stops the unit explicitly at boot on any device where
an older deploy left it enabled.

Reads `[server]` from config.ini, which config_templates/conf_template.ini no
longer ships -- brokers, TLS trust and the media host now live in fmu-core's
config.yaml. On a freshly provisioned unit those reads raise KeyError; a device
provisioned before that change keeps its [server] section, so it still runs
there. Do not revive this without porting it to config.yaml first. See
doc/decisions/20260729-rb5-config-single-source-of-truth.md.
"""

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
config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')
config['server']['dronenet']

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
    if message.topic == 'Security/mqtt_server/'+mqtt_username+'/avilink/fmu_cmd/curl_cmd':
        print('MQTT: ' , message.payload)
        os.system(message.payload)

def on_disconnect(client, userdata, rc):
    print("disconnecting reason  "  +str(rc))
def on_connect(client, userdata, flags, rc):
    client.subscribe("Security/system_info/time")
    client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/#")

mqtt_username = 'avicon'+config['fc_info']['displaySerial36']
pw = config['fc_info']['coreSerial36']

# start mqtt service
mqtt_client1 = mqtt.Client(mqtt_username+"_fmu_control")
mqtt_client1.username_pw_set(username=mqtt_username,password=pw)
mqtt_client1.tls_set(config['server']['certificates'])
mqtt_client1.tls_insecure_set(True)
mqtt_client1.on_message = on_message
mqtt_client1.on_connect = on_connect
mqtt_client1.on_disconnect = on_disconnect
mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.on_unsubscribe = on_unsubscribe
try:
    server = config['server']['dronenet']
    port = config['server'].getint('dronenet-port')
    print(server,port)
    mqtt_client1.connect(server, port) #connect to broker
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

# import shutil

# total, used, free = shutil.disk_usage("/")

# print("Total: %d GiB" % (total // (2**30)))
# print("Used: %d GiB" % (used // (2**30)))
# print("Free: %d GiB" % (free // (2**30)))

broadcastTime = 20000 #1sec
delay_time = 0.2
def runtime(client):

    while True:

        # internet_lost_handle
        client.toc = base.get_utc_time()
        if (client.toc - client.tic) > broadcastTime: 
            client.tic = base.get_utc_time()
            try:
                if os.path.ismount("/sdcard"):
                    total, used, free = shutil.disk_usage("/sdcard")    
                    sd_info =  {"Total":total, \
                                "Used": used, \
                                "Free": free,\
                                "Mount": True }	
                else:      
                    sd_info =  {"Total":0, \
                                "Used": 0, \
                                "Free": 0,\
                                "Mount": False }	
            except FileNotFoundError: 
                    sd_info =  {"Total":0, \
                                "Used": 0, \
                                "Free": 0,\
                                "Mount": False }		
            output = {"space":sd_info}
            time.sleep(delay_time)
            try:
                result = subprocess.Popen("curl -s localhost:11111/gst/record/status", shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                main_video_status = result.stdout.read().decode('utf-8')
                # print('main_video_status', main_video_status)
                try:
                    parsedJson = json.loads(main_video_status)
                    duration = int(parsedJson['duration'])
                    isRecording = bool(parsedJson['isRecording'])
                
                    res = {"main_video_status":parsedJson}
                    output.update(res)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding main cam JSON has failed')
            
            time.sleep(delay_time)
            try:
                result = subprocess.Popen("curl -s localhost:11111/gst/status", shell=True, stdout=subprocess.PIPE)
                main_video_setting = result.stdout.read().decode('utf-8')
                # print('main_video_setting', main_video_setting)
                try:
                    parsedJson = json.loads(main_video_setting)
                    qmmf_video_ID = int(parsedJson['CameraID'])

                    res = {"main_video_setting":parsedJson}
                    output.update(res)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding main cam JSON has failed')
            
            time.sleep(delay_time)
            # req sub video status
            try:
                result = subprocess.Popen("curl -s localhost:11112/gst/record/status", shell=True, stdout=subprocess.PIPE)
                sub_video_status = result.stdout.read().decode('utf-8')
                # print('sub_video_status',sub_video_status)
                try:
                    parsedJson = json.loads(sub_video_status)
                    duration = int(parsedJson['duration'])
                    isRecording = bool(parsedJson['isRecording'])

                    res = {"sub_video_status":parsedJson}
                    output.update(res)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding sub cam JSON has failed')
            
            time.sleep(delay_time)
            try:
                result = subprocess.Popen("curl -s localhost:11112/gst/status", shell=True, stdout=subprocess.PIPE)
                sub_video_setting = result.stdout.read().decode('utf-8')
                # print('sub_video_setting', sub_video_setting)
                try:
                    parsedJson = json.loads(sub_video_setting)
                    Format = parsedJson['Format']
                    
                    res = {"sub_video_setting":parsedJson}
                    output.update(res)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding main cam JSON has failed')
            
            time.sleep(delay_time)
            try:
                if os.path.exists('/dev/ttyACM0'):
                    result = subprocess.Popen("/home/avilon/rawBoson-master/rawBoson cD0003", shell=True, stdout=subprocess.PIPE)
                    rawboson = result.stdout.read().decode('utf-8').split( )
                    eZoom = rawboson[3]
                    # print( 'eZoom', eZoom)

                    result = subprocess.Popen("/home/avilon/rawBoson-master/rawBoson cB0004", shell=True, stdout=subprocess.PIPE)
                    rawboson = result.stdout.read().decode('utf-8').split( )
                    colorlut = rawboson[3]
                    # print( "colorlut", colorlut)	
                    
                    boson = {"boson":{ "eZoom":eZoom, \
                                        "colorlut": colorlut}	}
                    # print( "colorlut", boson)	
                    output.update(boson)
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding main cam JSON has failed')
            
            time.sleep(delay_time)
            print(json.dumps(output))
            client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/fmu_resp/camera_status", payload=json.dumps(output), qos=0, retain=False)
# while True:
#     a=0
runtime(mqtt_client1)




                        
