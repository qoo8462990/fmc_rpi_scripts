import paho.mqtt.client as mqtt
import time
import serial
import binascii
import crcmod
import uuid
import attr
import urllib.request
import sys
import pytz
import datetime
import os
import math
import socket
from multiprocessing import Process
import numpy as np
from numpy import base_repr
import subprocess
import ast
import json
import configparser
import io
import shutil
from serial import SerialException
import threading

# read rtk configuration
rtk_config = []
with open("/home/avilon/fmc_rpi_scripts/rtk_correction/rtk_config") as f:
    for line in f:
        line = line.rstrip("\n")   # remove only newline
        rtk_config.append(line)        # empty lines become ""
        
print(rtk_config)


running = True

def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

# f=open('/dev/shm/configuration/configuration')
# lines=f.readlines()
# _device_name = lines[0].split('\n')
# _broker_address = lines[1].split('\n')
# _rtk_station = lines[2].split('\n')
# _password = lines[28].split('\n')

config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')
config['server']['dronenet']

server = rtk_config[7]
port = config['server'].getint('dronenet-port')
mqtt_username = 'avicon'+config['fc_info']['displaySerial36']
pw = config['fc_info']['coreSerial36']

rtk_station = rtk_config[8]

print(server, port, mqtt_username, rtk_station)
###################################### mqtt service init #########################################################

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)

def on_message(client, userdata, message):
    if message.topic == 'Security/system_info/time':
        print("message topic: ", message.topic)
        client.server_latency = get_utc_time()-int(message.payload)
        client.server_alive = True
    elif message.topic == 'rtk/'+ rtk_station+'/mqtt_server/correction':
        client.rx_buffer = message.payload
        # try:
        ser.write(message.payload)
        # except SerialException as ex:
        #     print(ex)
        # print(binascii.hexlify(message.payload))
        print("message topic: ", message.topic,len(message.payload))

    
def ping_check_thread():
    global running
    while running:
        response = os.system("ping -c 1 -W 2 dronenet-tw-2.avilon.io > /dev/null 2>&1")
        if response != 0:
            print("Ping failed. Exiting...")
            running = False
            break
        time.sleep(5)  # ping every 5 seconds

# Start ping monitoring thread
ping_thread = threading.Thread(target=ping_check_thread)
ping_thread.start()

mqtt_client1 = mqtt.Client(mqtt_username+'_rtk_correction')
mqtt_client1.username_pw_set(username=mqtt_username,password=pw)

#mqtt_client1.tls_set(config['server']['certificates'])
#mqtt_client1.tls_insecure_set(True)

mqtt_client1.tls_set('/usr/lib/ssl/certs/ca-certificates.crt')
#mqtt_client1.tls_insecure_set(True)

mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.on_message = on_message
mqtt_client1.connect(server, port,keepalive=20)


mqtt_client1.subscribe("Security/system_info/time/#")
mqtt_client1.subscribe('rtk/'+ rtk_station +'/mqtt_server/correction/#')

mqtt_client1.loop_start()
mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0 
mqtt_client1.tic = 0
mqtt_client1.toc = 0 

mqtt_client1.tic = get_utc_time()
print('Starting receiving rtk correction -> FMU')

mqtt_client1.rx_buffer = bytearray()
num_of_bytes = 0
ser = serial.Serial(port = '/dev/FT_PORTB', baudrate = 38400,  bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)

while 1:
    try:
        mqtt_client1.toc = get_utc_time()
        if (mqtt_client1.toc - mqtt_client1.tic) > 500:

            # if len(mqtt_client1.rx_buffer) > 0:
            #     try:
            #         # ser.write("sadnlsas;ajs;dajsdsa;j;ldajdslajd;ljds;ljda;lja;ldsjdodjwas;ojdopjwqpodjojwqpodjwqojwqodjdwqpojwqjdwqodjwqpjdwqpoj")
            #         s = "23123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u9000000000000000000000000000000000000000000000000000000000000000000002321223123131313213213213213123u90000000000000000000000000000000000000000000000000000000000000000000023212"
            #         ser.write(mqtt_client1.rx_buffer)
            #         print(len(mqtt_client1.rx_buffer)) 
            #         mqtt_client1.rx_buffer = bytearray()
            #     except serial.SerialException as ex:
            #         print(ex) 
            # print('mqtt service checking')
            # check internet or server every 20s
            # because ffmpeg reconnect time = 4s
            mqtt_client1.tic = get_utc_time()
            # if not mqtt_client1.server_alive:
            #     print('server_timout or dead or internet lost')
                # os.system('sudo systemctl restart rtk_rover_correction.service')
            mqtt_client1.server_alive = False
            time.sleep(1)
        
        if not running:
            print("Exiting main loop...")
            mqtt_client1.loop_stop()
            mqtt_client1.disconnect()
            ser.close()
            break
    except KeyboardInterrupt:
        print("KeyboardInterrupt detected. Exiting...")
        mqtt_client1.loop_stop()
        mqtt_client1.disconnect()
        ser.close()
        running = False
        break
