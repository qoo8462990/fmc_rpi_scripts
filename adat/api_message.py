import json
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
import avilink_lib.avilink
import avilink_lib.waypoint
import serial

# Example API Page10  (From Orin)
orin_message_info_json_str = '''
{  "timestamp": 1715749001.500, 
   “message": [
    {      "info": “AI Can’t Find Target”},  ]
}
'''

orin_message_warning_json_str = '''
{  "timestamp": 1715749001.500, 
   “message": [
    {      "warning": “AI Can’t Find Target”},  ]
}
'''
orin_message_error_json_str = '''
{  "timestamp": 1715749001.500, 
   “message": [
    {      "error": “AI Can’t Find Target”},  ]
}
'''


def decode_api_json(json_str):

	# simlulate data
	data = json.loads(json_str)

	message = data.get("message", "")
	
	return message
