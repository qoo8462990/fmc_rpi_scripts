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
import config_profile
# os.system('sudo systemctl stop mqtt_avicon.service')	

parser = argparse.ArgumentParser(description="Your script description here")
parser.add_argument("-i", "--interface", choices=["wwan", "wifi", "p2p"], default="wifi", help="Specify the interface (wwan or wifi)")
parser.add_argument("-s", "--server", help="server profile for the primary broker (mqtt); see config_templates/servers/. Defaults to 'p2p' -- the primary broker is the p2p local server on every interface. mqtt2 is always the unit's global server; retarget it by editing config.yaml on the device")

args = parser.parse_args()
try:
    args = parser.parse_args()
except argparse.ArgumentError:
    # If an invalid argument is provided, set the default interface to wifi
    args = argparse.Namespace(interface="wifi", server=None)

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
data['internet']['type'] = args.interface

# The primary broker is the p2p local server, on every interface -- the link is
# always there and telemetry stays on-aircraft. mqtt2 is the unit's global
# server, so it reports out regardless. Retargeting mqtt2 at a site-local server
# is a hand edit of config.yaml on the device.
primary_name = args.server or 'p2p'
default_secondary = (config_profile.global_profile_from_ini(config['server'])
                     if config.has_section('server') else None)
primary, secondary = config_profile.resolve(primary_name, default_secondary)
# An mqtt2 already in config.yaml is the operator's: retargeting it at a
# site-local server is a hand edit, so re-provisioning must not revert it.
keep_secondary = config_profile.has_secondary(data)
config_profile.apply_profiles(data, primary, secondary, keep_secondary=keep_secondary)

# Media follows -i, not the broker: a p2p unit streams to the local server,
# wwan/wifi units to the global media host. This value also lands in the
# camera-app configs below.
media_profile = primary if args.interface == 'p2p' else (secondary or primary)
config_profile.apply_media(data, media_profile)

print("mqtt  <- server profile %s (%s)" % (primary_name, primary['host']))
if keep_secondary:
    print("mqtt2 kept as already configured (%s)" % data['mqtt2']['host'])
elif secondary:
    print("mqtt2 <- global server (%s)" % secondary['host'])
else:
    print("mqtt2 disabled (mqtt already is the global server)")
print("media <- %s (interface %s)" % (data['media']['host'], args.interface))

data['fc_info']['port'] = config['fmu_info']['avicon_port']
print("RB5 internet configuration is set to:",args.interface )


with open('/home/avilon/fmc_rpi_scripts/config.ini', 'w') as configfile:
    config.write(configfile)

# Write the janus section of a camera-app QMMF config.yaml.
# replace_line() is 0-indexed, so line_num N rewrites file line N+1.
# The new config layout has a dual-janus host block:
#   line 6  userID        line 19 userID2
#   line 7  host          (line 18 host2 left as committed default)
#   line 8  displayName   line 20 displayName2
#   line 9  room          line 21 room2
#   line 10 secret        line 22 secret2
#   line 11 pin           line 23 pin2
def write_janus_config(path, user_id, display_name, common_id, host):
    if not os.path.exists(path):
        return
    # primary janus host
    base.replace_line(path, 5,  "  userID: "      + user_id      + "\n")
    base.replace_line(path, 6,  "  host: "        + host         + "\n")
    base.replace_line(path, 7,  "  displayName: " + display_name + "\n")
    base.replace_line(path, 8,  "  room: "        + common_id    + "\n")
    base.replace_line(path, 9,  "  secret: "      + common_id    + "\n")
    base.replace_line(path, 10, "  pin: "         + common_id    + "\n")
    # second janus host (host2 on line 18 keeps its committed default)
    base.replace_line(path, 18, "  userID2: "      + user_id      + "\n")
    base.replace_line(path, 19, "  displayName2: " + display_name + "\n")
    base.replace_line(path, 20, "  room2: "        + common_id    + "\n")
    base.replace_line(path, 21, "  secret2: "      + common_id    + "\n")
    base.replace_line(path, 22, "  pin2: "         + common_id    + "\n")

serial10 = config['fc_info']['displaySerial10']
media_host = data['media']['host']

# config.yaml / config_cam1.yaml : primary camera, no id suffix
write_janus_config('/home/avilon/camera-app/cmd/rb5/config.yaml',
                   serial10, serial10, serial10, media_host)
write_janus_config('/home/avilon/camera-app/cmd/rb5/config_cam1.yaml',
                   serial10, serial10, serial10, media_host)
# config_cam2.yaml / config_thermal.yaml : second stream, userID +"2", displayName +"-2"
write_janus_config('/home/avilon/camera-app/cmd/rb5/config_cam2.yaml',
                   serial10 + "2", serial10 + "-2", serial10, media_host)
write_janus_config('/home/avilon/camera-app/cmd/rb5/config_thermal.yaml',
                   serial10 + "2", serial10 + "-2", serial10, media_host)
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
    mysql_password = getpass("Enter MySQL root password: ")
    cnx_avilon = mysql.connector.connect(user='root', password=mysql_password, host=config['server']['dronenet'])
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
