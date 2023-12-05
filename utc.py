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


# Now, you can access the data as a Python dictionary

data["RIDdata"][0]["BasicID"]["UASID"] = 'B-TA112004'


lat = 22.1234567
lng = 123.1234567

sys_time = 0
while True:
    time.sleep(1)

    data["RIDdata"][0]["Location"]["Latitude"] = float(lat)
    data["RIDdata"][0]["Location"]["Longitude"] = float(lng)
    # print(itow)
    print(data)
    # ret = client1.publish(topic="IPP3/Drone", payload=json.dumps(data), qos=0, retain=False)


# client1.loop_stop()




