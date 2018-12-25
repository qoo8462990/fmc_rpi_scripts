import paho.mqtt.client as mqtt
import time
import serial
import binascii
import urllib.request
import os
import sys
import pytz
import datetime


broker_address = "139.162.123.182"
port = 8883
device_name = "avicon1"

def is_internet_on():
	try:
		urllib.request.urlopen("http://www.google.com")
		return True
	except:
		return False
		
while not is_internet_on():
	pass
print('pass internet check')

def get_utc_time():
	return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)
def on_message(client1, userdata, message):
	if message.topic == 'Security/system_info/time':
		client1.server_latency = get_utc_time()-int(message.payload)
		client1.server_alive = True
	else:
		ser.write(message.payload)
		# print("message topic: ", message.topic)
		# print("message received: ", binascii.hexlify(message.payload))


LINK_OPERATION_COMMAND = 0xAA
LINK_OPERATION_RESPONSE = 0xAB
LINK_OPERATION_BROADCAST = 0xAC

LINK_PARSE_STATE_IDLE = 0
LINK_PARSE_STATE_GOT_START= 1
LINK_PARSE_STATE_GOT_OP = 2
LINK_PARSE_STATE_GOT_LENGTH =3
LINK_PARSE_STATE_GOT_SENDER_ID = 4
LINK_PARSE_STATE_GOT_RECIEVER_ID = 5
LINK_PARSE_STATE_GOT_PACKET_ID = 6
LINK_PARSE_STATE_GOT_PAYLOAD = 7
LINK_PARSE_STATE_GOT_CRC32 = 8
LINK_HEADER_LEN = 6
LINK_CRC32_LEN = 4
parser_state = LINK_PARSE_STATE_IDLE;
payload_length =0
buffer=[]
queue_buff=bytearray()
def decode(b):
	# print(binascii.hexlify(b.to_bytes(1,byteorder='little', signed=False)),end = " ")
	global parser_state, payload_length, buffer, idx, queue_buff
	
	if parser_state == LINK_PARSE_STATE_IDLE:
		if b==0x77:
			parser_state = LINK_PARSE_STATE_GOT_START
			idx = 0
			buffer= bytearray()
			buffer.append(b)
			idx = idx +1
			return 0

	elif parser_state == LINK_PARSE_STATE_GOT_START:
		if (b == LINK_OPERATION_COMMAND) or (b ==LINK_OPERATION_RESPONSE) or (b ==LINK_OPERATION_BROADCAST):
			parser_state = LINK_PARSE_STATE_GOT_OP
			buffer.append(b)
			idx = idx + 1
		else:
			parser_state = LINK_PARSE_STATE_IDLE


	elif parser_state == LINK_PARSE_STATE_GOT_OP:

		parser_state = LINK_PARSE_STATE_GOT_LENGTH;
		buffer.append(b)
		payload_length = b
		idx = idx +1
	elif parser_state == LINK_PARSE_STATE_GOT_LENGTH:

		if (payload_length != 0) and (payload_length <= 255) :
			buffer.append(b)
			idx = idx + 1

		if idx >= (LINK_HEADER_LEN + LINK_CRC32_LEN + payload_length):
			parser_state = LINK_PARSE_STATE_IDLE
			#
			if (buffer[5] == 1 ) or (buffer[5] == 4) or (buffer[5] == 5) or (buffer[5] == 15):
				#print("id:",buffer[5]," raw:",binascii.hexlify(buffer))
				queue_buff += buffer
				#client1.publish(topic="avicon/gcs_broadcast", payload=buffer)
				if len(queue_buff)>=200:
					client1.publish(topic="avicon/gcs_broadcast", payload=queue_buff)
					print("queue_push:",binascii.hexlify(queue_buff))
					queue_buff=bytearray()

num_of_bytes = 0
rx_buffer = bytearray()
ser = serial.Serial(port = '/dev/avilink_serial', baudrate = 1000000, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)

client1 = mqtt.Client(device_name)
client1.username_pw_set(username=device_name,password=device_name)
client1.tls_set('/home/pi/fmc_rpi_scripts/ca.crt')
client1.on_message = on_message
client1.connect(broker_address,port,keepalive=20)

client1.subscribe("Security/mqtt_server/"+device_name+"/avilink")
client1.subscribe("Security/landing_platform")
client1.subscribe("Security/system_info/time")
client1.loop_start()
client1.server_alive = True
client1.server_latency = 0 
print('Starting rounting fcu -> server')
# p=os.popen('sudo systemctl restart mqtt_avicon.service')
# p.read()
tic = get_utc_time()
while True:  
	toc = get_utc_time()
	if (toc - tic) > 50000: 
		# check internet or server every 5s
		# because ffmpeg reconnect time = 4s
		tic = get_utc_time()
		if client1.server_alive:
			print('Server<->FCU:',float(client1.server_latency)/10,'ms')
		else:
			# os.system('sudo systemctl restart mqtt_avicon.service')
			# os.system('sudo reboot')
			print('server_timout or dead or internet lost')
		client1.server_alive = False

#	print(ser.read())	
	for i in range(0, 200): 
		rx_byte = int.from_bytes(ser.read(), byteorder='little', signed=False)
		#decode(rx_byte)
		#rx_byte = i
		rx_buffer.append(rx_byte);
		num_of_bytes += 1
#	time.sleep(0.3)	


	if num_of_bytes >= 200 - 1:
		# print("publish to fcu_to_gcs:",binascii.b2a_hex(rx_buffer))
		client1.publish(topic="Security/"+device_name+"/mqtt_server/avilink", payload=rx_buffer, qos=0, retain=False)
		rx_buffer= bytearray()
		num_of_bytes = 0

client1.loop_stop()
ser.close()






