import binascii
import crcmod
import serial
import sys
import time
from pathlib import Path
import os
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from avilink_lib import avilink
import pyrebase
import argparse
import yaml

# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)

# Access the value on line 11 (/dev/ttyUSB1)
port_value = data['fc_info']['port']

# Print the result
print(port_value)
# exit()
# os.system('sudo systemctl restart avicon_upgrade.service')

parser = argparse.ArgumentParser()
parser.add_argument('-t', type=str,required=True)
parser.add_argument('-f', type=str,required=True)
parser.add_argument('-g', type=str,required=True)
args = parser.parse_args()
print(port_value, args.t,args.f)
# from firebase import firebase
config = {
    "apiKey": "AIzaSyBt2_wO12IXol5bVhjWPbUbrJ7eL01QHoU",
    "authDomain": "even-archway-228107.firebaseapp.com",
    "databaseURL": "https://even-archway-228107.firebaseio.com",
    "projectId": "even-archway-228107",
    "storageBucket": "even-archway-228107.appspot.com",
    "messagingSenderId": "103611492618",
    "appId": "1:1036114926186:web:b153584a43fa32930a4813"
}

p = '/home/avilon/fmc_rpi_scripts/'+args.f

file_path = Path() / p  # or Path('./doc.txt')
if os.path.exists(file_path):
	os.remove(file_path)

firebase = pyrebase.initialize_app(config)
storage = firebase.storage()
download = "/bin/"+args.g+"/"+args.f
# storage.child(download).download(filename="20230204_test.bin", path=os.path.basename(download))
os.system('sudo chmod o+w /home/avilon/fmc_rpi_scripts/')
storage.child(download).download(filename="/home/avilon/fmc_rpi_scripts/"+args.f,path=os.path.basename(download))
os.system('sudo systemctl stop mqtt_avicon.service')
time.sleep(3)
# exit()
crc32_func = crcmod.mkCrcFun(0x104c11db7, initCrc=0xFFFFFFFF, xorOut=0, rev=False)
verbose = True
def crc32_padding(data):

	if len(data)%4 == 0 :
		return data
	elif len(data)%4 == 1:
		return data+bytearray(b'\x00\x00\x00')
	elif len(data)%4 == 2:
		return data+bytearray(b'\x00\x00')
	elif len(data)%4 == 3:
		return data+bytearray(b'\x00')
	else:
		print("error!")
		return data

def padding_2048(data):

	remaining_bytes = 2048 - len(data)%2048
	return data + bytearray(remaining_bytes)


am = avilink.Monitor() 
avilink_pkt = avilink.AviLinkPacket()
is_receiving = False
idx = 0
buffer= bytearray()
decode_data = bytearray()
data_ready = False


program_start_time = time.time()


if os.path.exists(file_path):
	print("Download Upgrade File Success.")
else:
	print("Download Upgrade File Failed.")
	os.system('sudo systemctl start mqtt_avicon.service')	
	exit()

if os.path.exists(port_value):
	print("TTL Success.")
else:
	print("TTL Failed.")
	os.system('sudo systemctl start mqtt_avicon.service')	
	exit()


file_crc =0
file_size = file_path.stat().st_size
try:
	with open(p, 'rb') as f:
		file_crc = crc32_func(crc32_padding(f.read()))
		if verbose == True:
			print ("filecrc",file_crc)
except FileNotFoundError:
	os.system('sudo systemctl start mqtt_avicon.service')
	exit()


if verbose == True:
	print("encrypted_firmware plus iv:",  file_size)
	print("file_path:",file_path,"file_size:",file_size,"seq_num",file_size//2048)
init_packet,length = am.pack_firmware_transfer_init(avilink.AVILINK_COMPONENT_ID_APP,file_size,file_crc)
if verbose == True:
	print("firmware_transfer_init: ",init_packet)




with serial.Serial(port_value, 460800) as ser:
	ser.write(init_packet)
	num_of_packets = file_size//2048;
	if verbose == True:
		print("num_of_packets:",num_of_packets)
	f = open(file_path, 'rb') 
	encrypted_f = open(file_path, 'rb') 
	send_buff,length = am.pack_firmware_update_request(avilink.AVILINK_COMPONENT_ID_APP,0x55)
	ser.write(send_buff)
	start_time = time.time()
	is_recving_ack=False
	while is_recving_ack !=True:
		bs = ser.read(ser.in_waiting)
		for b in bs:
			if am.decode(avilink_pkt, b) == True:
				print("pkt op:",avilink_pkt.op," avilink_pkt.id ",avilink_pkt.id )
				if avilink_pkt.op == avilink.AVILINK_OPERATION_RESPONSE:
					if avilink_pkt.id == avilink.AVILINK_RES_FW_UPDATE_ID:
						response_status, seq_id,dummy = am.decode_response_firmware_status(avilink_pkt) 
						print("response_status",response_status)			
						if seq_id == 0  and response_status == 0:
							if verbose == True:
								print("got ack!")
								is_recving_ack =True
				elif avilink_pkt.op == avilink.AVILINK_OPERATION_BROADCAST:
					if avilink_pkt.id == avilink.AVILINK_HEARTBEAT_ID:	
						print("got heartbeat")

		if (time.time() - start_time ) >0.1:
			ser.write(init_packet)
			start_time = time.time()
			if verbose == True:
				print("debug: retrying init packet...")
		
		

				

	print("start transfering...")
	curr_seq_idx = 0

	while (curr_seq_idx+1) <num_of_packets:


		print("[{0:.2f}%]".format(curr_seq_idx/num_of_packets *100), end="\r")
		

		bs = ser.read(ser.in_waiting)
		for b in bs:
			if am.decode(avilink_pkt, b) == True:
				if avilink_pkt.op == avilink.AVILINK_OPERATION_RESPONSE:
					if avilink_pkt.id == avilink.AVILINK_RES_FW_UPDATE_ID:
						response_status, seq_id,dummy = am.decode_response_firmware_status(avilink_pkt) 
						ack	= response_status 
						curr_seq_idx = seq_id
						if verbose == True:
							print("ack:",ack," seq_id:",seq_id,"num of pkts",num_of_packets)
						if response_status == 0 or response_status == 5  or response_status==4:
							encrypted_f.seek(seq_id*2048)
							raw_slice =encrypted_f.read(2048)
							payload, length = am.pack_firmware_transfer_payload(avilink.AVILINK_COMPONENT_ID_APP, seq_id,raw_slice)
							ser.write(payload)


							
				

	print("[100%]")
	print("Flashing time consumption:",time.time()-program_start_time,"s")
	f.close()
	encrypted_f.close()		
	
	if os.path.exists(file_path):
		os.remove(file_path)	
		time.sleep(1)
	
	os.system('sudo systemctl start mqtt_avicon.service')	
	exit()

	# while True:
	# 	bs = ser.read(ser.in_waiting)
	# 	for b in bs:
	# 		if am.decode(avilink_pkt, b) == True:
	# 			if avilink_pkt.op == avilink.AVILINK_OPERATION_RESPONSE:
	# 				if avilink_pkt.id == avilink.AVILINK_RES_FW_UPDATE_ID:
	# 					response_status, seq_id, dummy = am.decode_response_firmware_status(avilink_pkt) 
	# 					if verbose == True:
	# 						print("ack:",ack," seq_id:",seq_id)		