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

def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

f=open('/dev/shm/configuration/configuration')
lines=f.readlines()
_device_name = lines[0].split('\n')
_broker_address = lines[1].split('\n')
_rtk_station = lines[2].split('\n')
_password = lines[28].split('\n')

broker_address = _broker_address[0]
port = 8883
device_name = _device_name[0]
rtk_station = _rtk_station[0]
password = _password[0]


print(broker_address, port, device_name, rtk_station)

###################################### mqtt service init #########################################################

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)

def on_message(client, userdata, message):
    print("message topic: ", message.topic)
    if message.topic == 'Security/system_info/time':
        client.server_latency = get_utc_time()-int(message.payload)
        client.server_alive = True
    elif message.topic == 'rtk/'+ rtk_station+'/mqtt_server/correction':
        ser.write(message.payload)
        # print(binascii.hexlify(message.payload))
        # print("message topic: ", message.topic)

    

mqtt_client1 = mqtt.Client(device_name+'_rtk_correction')
mqtt_client1.username_pw_set(username=device_name,password=password)
mqtt_client1.tls_set('/home/pi/fmc_rpi_scripts/key/'+broker_address+'.crt')
mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.on_message = on_message
mqtt_client1.connect(broker_address, port,keepalive=20)


mqtt_client1.subscribe("Security/system_info/time/#")
mqtt_client1.subscribe('rtk/'+ rtk_station +'/mqtt_server/correction/#')

mqtt_client1.loop_start()
mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0 
mqtt_client1.tic = 0
mqtt_client1.toc = 0 

mqtt_client1.tic = get_utc_time()
print('Starting receiving rtk correction -> FMU')

rx_buffer = bytearray()
num_of_bytes = 0
ser = serial.Serial(port = '/dev/ttyCorrection', baudrate = 38400,  bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)

while True:

    # internet_lost_handle
    mqtt_client1.toc = get_utc_time()
    if (mqtt_client1.toc - mqtt_client1.tic) > 50000: 
        # print('mqtt service checking')
        # check internet or server every 20s
        # because ffmpeg reconnect time = 4s
        mqtt_client1.tic = get_utc_time()
        if not mqtt_client1.server_alive:
            print('server_timout or dead or internet lost')
            os.system('sudo systemctl restart rtk_rover_correction.service')
        mqtt_client1.server_alive = False
