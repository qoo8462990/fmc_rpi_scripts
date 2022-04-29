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
mqtt_client1.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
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
    
def runtime(client):

    while True:

        # internet_lost_handle
        client.toc = base.get_utc_time()
        if (client.toc - client.tic) > 25000: 
            # check internet or server every 20s
            # because ffmpeg reconnect time = 4s
            client.tic = base.get_utc_time()
            # if not mqtt_client1.server_alive:
            #     print('server_timout or dead or internet lost')
            # client.server_alive = False

            # req main video status
            try:
                result = subprocess.Popen("curl -s localhost:11111/gst/record/status", shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                payload = result.stdout.read().decode('utf-8')
                print('main_video_status', payload)
                try:
                    parsedJson = json.loads(payload)
                    duration = int(parsedJson['duration'])
                    isRecording = bool(parsedJson['isRecording'])
                    # print(duration, isRecording)
                    client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/fmu_resp/main_video_status", payload=payload, qos=0, retain=False)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding main cam JSON has failed')

            try:
                result = subprocess.Popen("curl -s localhost:11111/gst/status", shell=True, stdout=subprocess.PIPE)
                payload = result.stdout.read().decode('utf-8')
                print('main_video_setting', payload)
                try:
                    parsedJson = json.loads(payload)
                    qmmf_video_ID = int(parsedJson['CameraID'])
                    # print(duration, isRecording)
                    client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/fmu_resp/main_video_setting", payload=payload, qos=0, retain=False)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding main cam JSON has failed')

            # req sub video status
            try:
                result = subprocess.Popen("curl -s localhost:11112/gst/record/status", shell=True, stdout=subprocess.PIPE)
                payload = result.stdout.read().decode('utf-8')
                print('sub_video_status',payload)
                try:
                    parsedJson = json.loads(payload)
                    duration = int(parsedJson['duration'])
                    isRecording = bool(parsedJson['isRecording'])
                    # print(duration, isRecording)
                    client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/fmu_resp/sub_video_status", payload=payload, qos=0, retain=False)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding sub cam JSON has failed')

            try:
                result = subprocess.Popen("curl -s localhost:11112/gst/status", shell=True, stdout=subprocess.PIPE)
                payload = result.stdout.read().decode('utf-8')
                print('sub_video_setting', payload)
                try:
                    parsedJson = json.loads(payload)
                    Format = parsedJson['Format']
                    # print(duration, isRecording)
                    client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/fmu_resp/sub_video_setting", payload=payload, qos=0, retain=False)
                except KeyError:  # includes simplejson.decoder.JSONDecodeError
                    print('Decoding JSON has failed')
            except ValueError:  # includes simplejson.decoder.JSONDecodeError
                print('Decoding main cam JSON has failed')


runtime(mqtt_client1)




                        
