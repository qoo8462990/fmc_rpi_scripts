import os
import paho.mqtt.client as mqtt
import socket
import sys
import binascii
import time
import serial
import configuration
import datetime
import pytz
import avilink
from multiprocessing import Process
import time
import psutil
import atexit
import base
import os 
from numpy import base_repr
import configparser
import io
import subprocess
import ast
import json

def base36encode(number, alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'):
    """Converts an integer to a base36 string."""
    if not isinstance(number, (int)):
        raise TypeError('number must be an integer')

    base36 = ''
    sign = ''

    if number < 0:
        sign = '-'
        number = -number

    if 0 <= number < len(alphabet):
        return sign + alphabet[number]

    while number != 0:
        number, i = divmod(number, len(alphabet))
        base36 = alphabet[i] + base36

    return sign + base36

def base36decode(number):
    return int(number, 36)

def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # doesn't even have to be reachable
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def replace_line(file_name, line_num, text):
    lines = open(file_name, 'r').readlines()
    lines[line_num] = text
    out = open(file_name, 'w+')
    out.writelines(lines)
    out.close()

def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

def convertIpToInt(ip):
    return sum([int(ipField) << 8*index for index, ipField in enumerate(reversed(ip.split('.')))])


#Get CPU temperature using 'vcgencmd measure_temp'                                      
def measure_temp():
    try:
        result = subprocess.Popen("cat /sys/devices/virtual/thermal/thermal_zone28/temp /sys/devices/virtual/thermal/thermal_zone29/temp /sys/devices/virtual/thermal/thermal_zone30/temp /sys/devices/virtual/thermal/thermal_zone31/temp /sys/devices/virtual/thermal/thermal_zone32/temp /sys/devices/virtual/thermal/thermal_zone33/temp /sys/devices/virtual/thermal/thermal_zone34/temp /sys/devices/virtual/thermal/thermal_zone36/temp", shell=True, stdout=subprocess.PIPE)
        payload = result.stdout.read().decode('utf-8')
        res = payload.split('\n')
        # print('temperature:', res,len(res))
        avg_temp = 0
        for i in range(0,8):
            avg_temp = avg_temp+ int(res[i])
        return int(avg_temp/8/1000)
    except ValueError:  # includes simplejson.decoder.JSONDecodeError
        print('Decoding main cam JSON has failed')
        return 0