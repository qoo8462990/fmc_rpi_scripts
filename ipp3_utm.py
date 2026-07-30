"""DEPRECATED (2026-07-30) -- not deployed.

Nothing invokes this: no systemd unit, no shell script, no importer.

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
import avilink
import json
import random
import ssl
from datetime import datetime
import configparser
import datetime
import pytz

broker_address = "97.74.84.233"
port = 8889


def is_internet_on():
	try:
		urllib.request.urlopen("http://www.google.com")
		return True
	except:
		return False

def get_utc_time():
    # Get the current UTC time
    current_utc_time = datetime.datetime.utcnow()

    # Define the time difference for GMT+8 (8 hours ahead)
    gmt_plus_8_timedelta = datetime.timedelta(hours=8)

    # Calculate the GMT+8 time by adding the time difference
    gmt_plus_8_time = current_utc_time + gmt_plus_8_timedelta

    # Format the GMT+8 time as "YYYY-MM-DDTHH:MM:SS.SSSZ"
    gmt_plus_8_time_str = gmt_plus_8_time.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    return gmt_plus_8_time_str

def unix_to_gps_time(unix_time, GMT):
    # Unix timestamp (seconds since January 1, 1970)

    # Convert the Unix timestamp to a datetime object in UTC
    utc_time = datetime.datetime.utcfromtimestamp(unix_time)
    print(unix_time)

    # Create a UTC timezone object
    utc_timezone = pytz.timezone("UTC")

    # Localize the UTC time with the UTC timezone
    localized_time = utc_timezone.localize(utc_time)

    # Create a GMT+8 (China Standard Time) timezone object
    cst_timezone = pytz.timezone(GMT)  # GMT+8 timezone

    # Convert the localized time to GMT+8
    cst_time = localized_time.astimezone(cst_timezone)
    print(cst_time.strftime("%Y-%m-%dT%H:%M:%S"))

    # Print the GPS time in GMT+8
    # print("GPS Time (GMT+8):", cst_time.strftime("%Y-%m-%dT%H:%M:%S"))
    # return cst_time.strftime("%Y-%m-%dT%H:%M:%S")


    # Define the GPS epoch (January 6, 1980)
    gps_epoch = datetime.datetime(1980, 1, 6)

    # GPS time parameters
    itow = unix_time  # Replace with your ITOW value (seconds)

    # Calculate UTC time by adding ITOW to the GPS epoch
    utc_time = gps_epoch + datetime.timedelta(seconds=itow)

    # Create a UTC timezone object
    utc_timezone = pytz.timezone("UTC")

    # Localize the UTC time with the UTC timezone
    localized_time = utc_timezone.localize(utc_time)

    # Convert the localized time to a specific time zone if needed
    # Example: Convert to US Eastern Time (ET)
    et_timezone = pytz.timezone("US/Eastern")
    et_time = localized_time.astimezone(et_timezone)

    # Print the UTC time and the time in a different timezone if required
    print("UTC Time:", localized_time.strftime("%Y-%m-%d %H:%M:%S"))
    print("US Eastern Time (ET):", et_time.strftime("%Y-%m-%d %H:%M:%S"))

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')    
def current_milli_time():
    return round(time.time() * 1000)
def on_message(client1, userdata, message):
	
	# ser.write(message.payload)
	print("message topic: ", message.topic, message.payload.decode('utf-8'))
	# print(datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3], "message received: ",  message.topic)
	# print(datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3], "message received: ",  message.topic, binascii.hexlify(message.payload))
	
def on_connect(client, userdata, flags, rc):
	print(rc)
	if rc == 0:
		print("connected ok")
	else:
		print("connected fail")

	print("\nSuccessfully Log on as an mqtt_server_avilink\n")

client1 = mqtt.Client("avilon")
client1.username_pw_set(username="avilon",password="Avilon@6495")
client1.tls_set(config['server']['certificates'])
client1.tls_insecure_set(True)
# client1.tls_set(ca_certs='./tw_server.crt',tls_version=ssl.PROTOCOL_TLSv1_1)
# client1.tls_insecure_set(True)


client1.on_message = on_message
client1.on_connect = on_connect
client1.on_subscribe = on_subscribe


ret = {"name":"device_lwt", 
		"pkg_id":"device_lwt", 
		"pkg_type":"req",
		"timestamp":"",
		"serail":" ",
		"online":""}
ret['timestamp'] = "1234"
ret['serail'] = "avicon"

# Tell server device is offline now
ret['online'] = 0
offline_msg = json.dumps(ret)
# client1.will_set(topic = "Security/"+device_name+"/mqtt_server/avilink/will", payload = offline_msg , qos = 2, retain = True)
try:
    print(broker_address,port)
    client1.connect(broker_address, port) #connect to broker
except:
    time.sleep(10)
    print('connection failed')

# Tell server device is online now
ret['online'] = 1
online_msg = json.dumps(ret)
# client1.publish(topic = "Security/"+device_name+"/mqtt_server/avilink/will", payload =online_msg , qos = 2, retain = True)


# client1.subscribe("Security/mqtt_server/"+device_name+"/avilink/#")
# client1.subscribe("Security/landing_platform")
# client1.subscribe("Security/system_info/time/#")
# client1.subscribe("rtk/#")
client1.subscribe("IPP3/Drone/#")
client1.subscribe("#")

client1.loop_start()

a = avilink.Monitor() 
packet = avilink.AviLinkPacket()

utm_json = json_data = '''
{
    "Version": "F3411.22a",
    "RIDdata": [
        {
            "BasicID": {
                "IDType": 0,
                "UASType": 0,
                "UASID": "B-IAA221485"
            },
            "Location": {
                "Status": 0,
                "TrackDirection": 0,
                "GroundSpeed": 0,
                "VerticalSpeed": 0,
                "Latitude": 0,
                "Longitude": 0,
                "Height": 0,
                "PressureAltitude": 0,
                "GeoAltitude": 0,
                "HAccuracy": 0,
                "VAccuracy": 0,
                "SpAccuracy": 0,
                "BaroAccuracy": 0,
                "TSAccuracy": 0,
                "TimeStamp": 0,
                "GPSTime": "2023-04-12T06:49:14.114Z"
            },
            "Authentication": {
                "AuthType": 0,
                "AuthData": ""
            },
            "SelfID": {
                "Type": 0,
                "Description": "HJUAV001"
            },
            "System": {
                "LocationSource": 0,
                "Latitude": 0.0,
                "Longitude": 0.0,
                "GroupCount": 0,
                "GroupRadius": 0,
                "GroupAltitude": 0,
                "UnixTimeStamp": 0
            },
            "Operator": {
                "ID": "G122014441"
            }
        }
    ]
}
'''
data = json.loads(json_data)


config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')
config['server']['dronenet']
mqtt_username = config['fc_info']['displaySerial36']
pw = config['fc_info']['coreSerial36']



# Now, you can access the data as a Python dictionary

data["RIDdata"][0]["BasicID"]["UASID"] = 'B-TA112004'
data["RIDdata"][0]["SelfID"]["Description"] = mqtt_username
print(data)

while True:

	final_buff=bytearray()

	time.sleep(1) # 1 device
	filePath = '/home/avilon/exchangeData/latlng.ini'

	with open(filePath, 'r') as file:
		first_line = file.readline()
		# print(first_line)
		fields = first_line.split(',')
	if len(fields) == 5:
		itow = int(fields[1])
		alt = "{:.2f}".format(float(fields[2]))
		lat = "{:.7f}".format(float(float(fields[3])*0.0000001))
		lng = "{:.7f}".format(float(float(fields[4])*0.0000001))

			# Print the extracted values
		data["RIDdata"][0]["Location"]["Latitude"] = float(lat)
		data["RIDdata"][0]["Location"]["Longitude"] = float(lng)
		data["RIDdata"][0]["Location"]["Height"] = float(alt)
		data["RIDdata"][0]["Location"]["GPSTime"] = get_utc_time()
		# print(itow)
		print(data)
		ret = client1.publish(topic="IPP3/Drone", payload=json.dumps(data), qos=0, retain=False)


client1.loop_stop()




