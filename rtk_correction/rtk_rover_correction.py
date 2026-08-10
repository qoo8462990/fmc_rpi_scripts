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
import ssl
import yaml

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

with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)

server1 = data['mqtt']['host']
port1 = data['mqtt']['port']
mqtt_username = 'avicon'+config['fc_info']['displaySerial36']
pw = config['fc_info']['coreSerial36']

rtk_station = rtk_config[8]

print(server1, port1, mqtt_username, rtk_station)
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


SYSTEM_CA = '/usr/lib/ssl/certs/ca-certificates.crt'

def set_tls(mq_client, broker_cfg):
    # Trust is declared per broker in config.yaml, never inferred from the host
    # being an IP or a name: a local server may be reached by IP or mDNS and
    # still ship its own CA. Mirrors fmu-core/cmd/rb5/tls.go NewTLSConfig().
    host = broker_cfg.get('host')
    if broker_cfg.get('self_sign_certificate'):
        ca_path = broker_cfg.get('self_sign_certificate_path')
        if ca_path and os.path.isfile(ca_path):
            mq_client.tls_set(ca_path)
            print('[tls %s] self-signed cert loaded from %s' % (host, ca_path))
        else:
            # fmu-core falls back to an empty CA pool here and connects anyway
            # because it sets InsecureSkipVerify; CERT_NONE is the paho equivalent.
            mq_client.tls_set(cert_reqs=ssl.CERT_NONE)
            print('[tls %s] no usable CA at %r, verification disabled' % (host, ca_path))
        mq_client.tls_insecure_set(True)
    else:
        mq_client.tls_set(SYSTEM_CA)
        print('[tls %s] public CAs (system trust store)' % host)

def on_connect(client, userdata, flags, rc):
    # subscribe on every (re)connect, an inline subscribe is lost while offline
    client.subscribe("Security/system_info/time/#")
    client.subscribe('rtk/'+ rtk_station +'/mqtt_server/correction/#')

mqtt_client1 = mqtt.Client(mqtt_username+'_rtk_correction')
mqtt_client1.username_pw_set(username=mqtt_username,password=pw)
set_tls(mqtt_client1, data['mqtt'])

mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.on_message = on_message
mqtt_client1.on_connect = on_connect
# connect in background with auto-retry, so an unreachable broker
# does not block or kill the other one
mqtt_client1.reconnect_delay_set(min_delay=1, max_delay=30)
mqtt_client1.connect_async(server1, int(port1),keepalive=20)

mqtt_client1.loop_start()
mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0
mqtt_client1.tic = 0
mqtt_client1.toc = 0

mqtt_client1.tic = get_utc_time()

mqtt_client1.rx_buffer = bytearray()

# second mqtt service: broker from config.yaml mqtt2, skipped when absent, disabled or same as server1
mqtt_client2 = None
mqtt2_config = data.get('mqtt2') or {}
server2 = mqtt2_config.get('host')
port2 = mqtt2_config.get('port', port1)
if server2 and server2 != server1 and mqtt2_config.get('enable', True):
    mqtt_client2 = mqtt.Client(mqtt_username+'_rtk_correction_2')
    mqtt_client2.username_pw_set(username=mqtt_username,password=pw)
    set_tls(mqtt_client2, mqtt2_config)

    mqtt_client2.on_subscribe = on_subscribe
    mqtt_client2.on_message = on_message
    mqtt_client2.on_connect = on_connect

    mqtt_client2.server_alive = True
    mqtt_client2.server_latency = 0
    mqtt_client2.tic = get_utc_time()
    mqtt_client2.toc = 0
    mqtt_client2.rx_buffer = bytearray()
    print(server2, port2, mqtt_username, rtk_station)
    mqtt_client2.reconnect_delay_set(min_delay=1, max_delay=30)
    mqtt_client2.connect_async(server2, int(port2),keepalive=20)
    mqtt_client2.loop_start()

print('Starting receiving rtk correction -> FMU')
num_of_bytes = 0
ser = serial.Serial(port = '/dev/FT_PORTB', baudrate = 460800,  bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)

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
            if mqtt_client2 is not None:
                mqtt_client2.loop_stop()
                mqtt_client2.disconnect()
            ser.close()
            break
    except KeyboardInterrupt:
        print("KeyboardInterrupt detected. Exiting...")
        mqtt_client1.loop_stop()
        mqtt_client1.disconnect()
        if mqtt_client2 is not None:
            mqtt_client2.loop_stop()
            mqtt_client2.disconnect()
        ser.close()
        running = False
        break
