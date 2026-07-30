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
parser.add_argument("-s", "--server", help="server profile for the primary broker (mqtt); see config_templates/servers/. Defaults to 'p2p' -- the primary broker is the p2p local server on every interface. mqtt2 is never written by provisioning: add or retarget it by editing config.yaml on the device")

args = parser.parse_args()
try:
    args = parser.parse_args()
except argparse.ArgumentError:
    # If an invalid argument is provided, set the default interface to wifi
    args = argparse.Namespace(interface="wifi", server=None)

config_file='/home/avilon/fmc_rpi_scripts/config.ini'
if not os.path.exists(config_file):
    # One template, generated rather than chosen. The four old templates differed
    # only in [server], and brokers no longer come from here at all -- so there is
    # nothing left to pick between. Provisioning stays non-interactive, which
    # matters because shell/fmu_internet_setup.sh runs this script unattended; a
    # prompt here would hang the boot.
    #
    # This variant does not read the FCU, so the template's placeholder serials
    # survive: a freshly generated config.ini has no real identity until fmu_init.py
    # runs.
    template = '/home/avilon/fmc_rpi_scripts/config_templates/conf_template.ini'
    shutil.copy(template, config_file)
    print("No config.ini detected; generated from config_templates/conf_template.ini")
    # [server] is long gone from the template -- brokers come from the server
    # profiles now. avicon_port is the one value here nothing else can guess.
    print("Check [fmu_info] avicon_port matches this unit's FCU serial port.")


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

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

packet_mq = avilink.AviLinkPacket()
avi_mq = avilink.Monitor()


# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)

# Access the value on line 11 (/dev/ttyUSB1)
port_value = config['fmu_info']['avicon_port']

# replace yaml file 
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)
# Access the value on line 11 (/dev/ttyUSB1)
data['internet']['type'] = args.interface

# The primary broker is the p2p local server, on every interface -- the link is
# always there and telemetry stays on-aircraft. mqtt2 is never written here: the
# second broker is a hand edit of config.yaml on the device, so re-provisioning
# leaves whatever is there alone.
primary_name = args.server or 'p2p'
primary = config_profile.load_profile(primary_name)
config_profile.apply_primary(data, primary)

# Media follows -i, not the broker. On p2p the stream stays on-aircraft, so it
# goes to the p2p host; otherwise it goes to a region's media host -- the server
# -s named, or the hardcoded default region when the primary is p2p and so has no
# media host reachable off-aircraft. This value also lands in the camera-app
# configs below, so it decides where video goes.
if args.interface == 'p2p' or primary_name != 'p2p':
    media_profile = primary
else:
    media_profile = config_profile.load_profile(config_profile.DEFAULT_REGION)
config_profile.apply_media(data, media_profile.get('media_host'))

print("mqtt  <- server profile %s (%s)" % (primary_name, primary['host']))
print("mqtt2 untouched (hand-edited in config.yaml; provisioning never writes it)")
print("media <- %s (interface %s)" % (data['media']['host'], args.interface))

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

