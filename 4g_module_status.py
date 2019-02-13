import paho.mqtt.client as mqtt
import time
import serial
import binascii
import crcmod
import uuid
import avilink
import configuration
import attr
import sys
import pytz
import datetime
import os
import math
import numpy as np
from multiprocessing import Process


conf = configuration.avicon_computer()
avi = avilink.Monitor() 

def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

ser_4G = serial.Serial(
        port='/dev/ttyUSB4',
        baudrate=115200,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        bytesize=serial.EIGHTBITS,
        timeout=1
)

print('4g_module_status Broadcast')
def serial_4g_send_at():
	tic = 0
	toc = 0
	while True:
		# internet_lost_handle
		toc = get_utc_time()
		if (toc - tic) > 10000: 
			ser_4G.write(bytes(b'AT+CSQ\r'))
			# ser_4G.write(bytes(b'AT+COPS?\r'))
			tic = get_utc_time()
		
def serial_4g_receive():
	mqtt_client1 = mqtt.Client(conf.device_name+"_4g_module_status")
	mqtt_client1.username_pw_set(username=conf.device_name,password=conf.device_name)
	mqtt_client1.tls_set('/home/pi/fmc_rpi_scripts/ca.crt')
	mqtt_client1.connect(conf.broker_address,conf.port,keepalive=20)
	mqtt_client1.loop_start()

	rx_buffer = bytearray()
	while True: 
		rx_buffer = ser_4G.readline()
		at_command = str(rx_buffer, encoding = "utf-8")
		at_command_info = at_command.split( )


		if len(at_command_info) == 2: # csq len
			if at_command_info[0] == '+CSQ:':
				csq_value = at_command_info[1].split(",")
				print(at_command_info[0],csq_value[0],csq_value[1])
				
				send_buff, length = avi.pack_4g_module_info_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,
																int(csq_value[0]),
																int(csq_value[1]),
																0,
																0,
																0,
																0)
				mqtt_client1.publish(topic="Security/"+conf.device_name+"/mqtt_server/avilink", payload=send_buff, qos=2, retain=False)			
		rx_buffer = bytearray()


if __name__ == '__main__':
    Process(target=serial_4g_send_at).start()
    Process(target=serial_4g_receive).start()

