import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import os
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
import yaml
import binascii
from itertools import count
from sqlite3 import Timestamp
import crcmod
import sys
import time
from pathlib import Path
import os
import paho.mqtt.client as mqtt
from struct import *
from influxdb import InfluxDBClient
import argparse
import math
import urllib.request
from multiprocessing import Process
import urllib3
import time
import datetime
import pytz
from getpass import getpass
import hashing_passwords as hp
import mysql.connector
from enum import IntEnum
import json
import ast
import yaml
# import sendEmail as sendEmail

# Init configure lines start
import shutil
import glob
# os.system('sudo systemctl stop mqtt_avicon.service')	

parser = argparse.ArgumentParser(description="Your script description here")
parser.add_argument("-i", "--interface", choices=["wwan", "wifi", "p2p"], default="wifi", help="Specify the interface (wwan or wifi)")

args = parser.parse_args()
try:
    args = parser.parse_args()
except argparse.ArgumentError:
    # If an invalid argument is provided, set the default interface to wifi
    args = argparse.Namespace(interface="wifi")

config_file='/home/avilon/fmc_rpi_scripts/config.ini'
if not os.path.exists(config_file):
    template_folder = '/home/avilon/fmc_rpi_scripts/config_templates'
    templates  = glob.glob("{}/*.ini".format(template_folder))

    print("No configure file detected.")
    print("Please select a template to initialize with: ")
    for i,file_path in enumerate(templates):
        base_name = os.path.basename(file_path).split(".")[0]
        print(f"[{i}] {base_name}")

    # Ask the user to select a file by its index
    user_input = input("Enter the index: ")

    # Ensure the input is an integer and within the range of available files
    try:
        file_index = int(user_input)
        if 0 <= file_index < len(templates):
            selected_file = templates[file_index]
            print(f"Selected: {selected_file}")
        else:
            print("Error: Index out of range.")
            exit()
    except ValueError:
        print("Error: Please enter a valid integer index.")
        exit()

    template = selected_file
    shutil.copy(template, config_file)
    print("After modify the config.ini , run this script again...")
    exit()


# Init indoor START
print("Initializing indoor config...")
indoor_setting_template = "/home/avilon/fmc_rpi_scripts/indoor_config/setting_template.json"
indoor_setting_template_to = '/home/avilon/fmc_rpi_scripts/indoor_config/setting.json'
if os.path.exists(indoor_setting_template_to):
    #test file empty
    with open(indoor_setting_template_to) as file:
        if len(file.read())==0:
            print("Detect empty config file. Try to fix it...")
            shutil.copy(indoor_setting_template, indoor_setting_template_to)
            print("Overwrite indoor config done.")
        else:
            print("indoor setting already exist, skip.")
else:
    shutil.copy(indoor_setting_template, indoor_setting_template_to)
# Init indoor END

# Init configure lines End

config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')
config['server']['dronenet']

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

packet_mq = avilink.AviLinkPacket()
avi_mq = avilink.Monitor()


# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)

# Access the value on line 11 (/dev/ttyUSB1)
port_value = config['fmu_info']['avicon_port']

# Print the result
print(port_value)

with serial.Serial(port_value, 460800) as ser:

    got_heartbeat = False
    while not got_heartbeat:

        bs = ser.read(ser.in_waiting)
        for b in bs:
            if avi.decode(packet, b) == True:
                if packet.op == avilink.AVILINK_OPERATION_BROADCAST:
                    if packet.id == avilink.AVILINK_HEARTBEAT_PKT_ID:
                        print("got heartbeat")

                        system_time, state,  error, uav_type= avi.decode_heartbeat(packet) 

                        print("heartbeat state:",system_time, state,  error, uav_type)
                        got_heartbeat = True

    param_id = 0
    param_type = 4
    ack = 0
    _payload,length = avi.pack_cmd_request_fc_ver_and_id(avilink.AVILINK_COMPONENT_ID_APP, 1 )
    print(_payload)
    ser.write(_payload)
    start_time = 0

    got_fc_ver_resp = False
    while not got_fc_ver_resp :

        if (time.time() - start_time ) >0.05:
            start_time = time.time()
            ser.write(_payload)
            print("resending...")

        bs = ser.read(ser.in_waiting)
        for b in bs:
            if avi.decode(packet, b) == True:
                # print("got it",packet)
                if packet.op == avilink.AVILINK_OPERATION_RESPONSE:
                    
                    if packet.id == avilink.AVILINK_CMD_REQUEST_FC_VER_AND_ID:
                        print(binascii.hexlify(packet.payload))
                        print("got fc version")
                        firmware_ver = []
                        core_id = []
                        display_id = []
                        ack,firmware_ver,boot_ver,core_id,display_id= avi.decode_resp_request_fc_ver_and_id(packet) 
                        print("ack:", ack)
                        print("firmware_ver:",firmware_ver )
                        print("boot ver:",boot_ver)
                        print("core_id:", binascii.hexlify(core_id) )
                        print("display_id:",binascii.hexlify(display_id) )
                        
                        try:
                            firmware_ver_str  = firmware_ver.decode('utf-8')
                            boot_ver_str  = boot_ver.decode('utf-8')
                            print("firmware_ver:",firmware_ver_str )
                            print("boot ver:",boot_ver_str)
                        except:
                            firmware_ver_str  = "bootloader"
                            boot_ver_str  = "bootloader"
                        
                        display_id_int  = int.from_bytes( display_id, byteorder='little', signed=False )
                        core_id_int  = int.from_bytes( core_id, byteorder='little', signed=False )
                        print("order is LSB")
                        print("core id(hex):", hex(core_id_int),"len:",len(core_id))
                        print("core id(base10):", core_id_int)
                        print("core id(base36):", base.base36encode(core_id_int))
                        print("core id(base36 numpy)", base_repr(core_id_int, 36))
                        print("display id(hex):", hex(display_id_int),"len:",len(display_id))
                        print("display id(base10):", display_id_int)
                        print("display id(base36):", base.base36encode(display_id_int))
                        print("display id(numpy base36):", base_repr(display_id_int, 36))

                        got_fc_ver_resp = True





config['fc_info']['displaySerial36'] = base.base36encode(display_id_int)
if config['fmu_info'].getint('telemetry_code') > 3:
    config['fc_info']['displaySerial10'] = str(int(display_id_int/100000))
else:
    config['fc_info']['displaySerial10'] = str(int(display_id_int))
config['fc_info']['coreSerial36'] = base.base36encode(core_id_int)
config['fc_info']['coreSerial10'] =  str(core_id_int)
config['fc_info']['firmwareVer'] = firmware_ver_str
config['fc_info']['bootVer'] = boot_ver_str
# overwrite the fcu info



# replace yaml file 
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)
# Access the value on line 11 (/dev/ttyUSB1)
data['mqtt']['host'] = config['server']['dronenet']
data['media']['host'] = config['server']['media-dronenet']
data['internet']['type'] = args.interface
if args.interface == 'p2p':
    data['internet']['type'] = 'wifi'
    data['mqtt']['host'] = '192.168.225.55'
    data['media']['host'] = '192.168.225.55'
    data['media']['host'] = '192.168.225.55'
    data['mqtt']['self_sign_certificate'] = True
    config['server']['certificates'] = "/home/avilon/rb5_server/dronenet-repo/tls_ca_cert/server.crt"
else:
    data['mqtt']['self_sign_certificate'] = False
    config['server']['certificates'] = "/usr/lib/ssl/certs/ca-certificates.crt"
data['fc_info']['port'] = config['fmu_info']['avicon_port']
print("RB5 internet configuration is set to:",args.interface )


with open('/home/avilon/fmc_rpi_scripts/config.ini', 'w') as configfile:
    config.write(configfile)

qmmf_streaming_path = '/home/avilon/camera-app/cmd/rb5/config.yaml'
if os.path.exists(qmmf_streaming_path):
    base.replace_line(qmmf_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 6, "  host: "+ data['media']['host']+"\n")
    base.replace_line(qmmf_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
qmmf_streaming_path = '/home/avilon/camera-app/cmd/rb5/config_thermal.yaml'
if os.path.exists(qmmf_streaming_path):
    base.replace_line(qmmf_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"2\n")
    base.replace_line(qmmf_streaming_path, 6, "  host: "+ data['media']['host']+"\n")
    base.replace_line(qmmf_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"-2\n")
    base.replace_line(qmmf_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
qmmf_streaming_path = '/home/avilon/camera-app/cmd/rb5/config_cam1.yaml'
if os.path.exists(qmmf_streaming_path):
    base.replace_line(qmmf_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 6, "  host: "+ data['media']['host']+"\n")
    base.replace_line(qmmf_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
qmmf_streaming_path = '/home/avilon/camera-app/cmd/rb5/config_cam2.yaml'
if os.path.exists(qmmf_streaming_path):
    base.replace_line(qmmf_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"2\n")
    base.replace_line(qmmf_streaming_path, 6, "  host: "+ data['media']['host']+"\n")
    base.replace_line(qmmf_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"-2\n")
    base.replace_line(qmmf_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(qmmf_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
v4l2_streaming_path = '/home/avilon/camera-app-v4l2/cmd/rb5/config.yaml'
if os.path.exists(v4l2_streaming_path):
    base.replace_line(v4l2_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"2\n")
    base.replace_line(v4l2_streaming_path, 6, "  host: "+ data['media']['host']+"\n")
    base.replace_line(v4l2_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"-2\n")
    base.replace_line(v4l2_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(v4l2_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(v4l2_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
v4l2_streaming_path = '/home/avilon/camera-app-itl612/cmd/rb5/config.yaml'
if os.path.exists(v4l2_streaming_path):
    base.replace_line(v4l2_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"2\n")
    base.replace_line(v4l2_streaming_path, 6, "  host: "+ data['media']['host']+"\n")
    base.replace_line(v4l2_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"-2\n")
    base.replace_line(v4l2_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(v4l2_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
    base.replace_line(v4l2_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")

with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'w') as file:
    yaml.dump(data, file, default_flow_style=False)


# os.system('sudo systemctl start mqtt_avicon.service')	
# os.system('sudo systemctl restart 4g_online.service')	
# Register to server
deviceName = 'avicon'+config['fc_info']['displaySerial36']
pw = config['fc_info']['coreSerial36']
hash_pw = hp.make_hash(pw)
print (deviceName, pw, hash_pw, data['mqtt']['host'])

if args.interface != 'p2p':
    cnx_avilon = mysql.connector.connect(user='root', password='avilon1205mysql',host=config['server']['dronenet'])
    cursor_avilon = cnx_avilon.cursor()

    sql = "DELETE FROM mqttauth.users WHERE (username = '%s')" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.users (username, pw) VALUES ('%s', '%s');" % (deviceName, hash_pw)
    cursor_avilon.execute(sql)

    sql = "DELETE FROM mqttauth.acls WHERE (username = '%s')" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'rtk/#');" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'Security/system_info/time/#');" % (deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'Security/%s/mqtt_server/avilink/#');" % (deviceName, deviceName)
    cursor_avilon.execute(sql)
    sql = "INSERT INTO mqttauth.acls (username, topic) VALUES ('%s', 'Security/mqtt_server/%s/avilink/#');" % (deviceName, deviceName)
    cursor_avilon.execute(sql)

    sql = "SELECT * FROM avilon.Device WHERE (SerialNumber = '%s');" %(deviceName)
    cursor_avilon.execute(sql)

    result = cursor_avilon.fetchone()

    if result == None:
        print("add drone to MySQL Device Table")
        sql = "INSERT INTO avilon.Device (SerialNumber) VALUES ('%s');" % (deviceName)
        cursor_avilon.execute(sql)
    else:
        print("No need to add drone to MySQL avilon.Device table")
    # sql = "DELETE FROM avilon.Device WHERE (SerialNumber = '%s')" % (deviceName)
    # cursor_avilon.execute(sql)
    # sql = "INSERT INTO avilon.Device (SerialNumber) VALUES ('%s');" % (deviceName)
    # cursor_avilon.execute(sql)
    cnx_avilon.commit()

    print('Adding device to MySQL ok')
