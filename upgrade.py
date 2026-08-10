import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import os
import configuration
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
import io
import shutil
from pathlib import Path
import yaml
import pyrebase
import ssl
from avilink_lib import avilink
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from multiprocessing import Process,Queue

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

mqtt_clients = []

def sendResponse(client,action):
    try:
        print(client)
        respJson = {"pkg_type":"res","pkg_id":'aviconUpgrade',"timestamp":base.get_utc_time(),"action":action}
        respPayload = json.dumps(respJson)
        # publish response to every connected broker (mqtt + mqtt2)
        for mq_client in (mqtt_clients or [client]):
            mq_client.publish(topic = 'Security/'+mqtt_username+'/mqtt_server/avilink/fmu_resp/upgrade', payload = respPayload , qos = 0, retain = False)
    except Exception as e:
        print(e)


def upgrade(client,port_value,upgrade_group,upgrade_file):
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

    p = '/home/avilon/fmc_rpi_scripts/'+upgrade_file

    file_path = Path() / p  # or Path('./doc.txt')
    if os.path.exists(file_path):
        os.remove(file_path)

    firebase = pyrebase.initialize_app(config)
    storage = firebase.storage()
    download = "/bin/"+upgrade_group+"/"+upgrade_file
  
    storage.child(download).download(filename="/home/avilon/fmc_rpi_scripts/"+upgrade_file,path=os.path.basename(download))
    os.system('sudo systemctl stop mqtt_avicon.service')
    print("stop mqtt_avicon.service")
    time.sleep(3)
    crc32_func = crcmod.mkCrcFun(0x104c11db7, initCrc=0xFFFFFFFF, xorOut=0, rev=False)
    verbose = True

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
        return False

    if os.path.exists(port_value):
        print("TTL Success.")
    else:
        print("TTL Failed.")
        os.system('sudo systemctl start mqtt_avicon.service')	
        return False

    file_crc =0
    file_size = file_path.stat().st_size
    try:
        with open(p, 'rb') as f:
            file_crc = crc32_func(crc32_padding(f.read()))
            if verbose == True:
                print ("filecrc",file_crc)
    except FileNotFoundError:
        os.system('sudo systemctl start mqtt_avicon.service')
        print("FileNotFoundErrorm...start mqtt_avicon.service")
        return False

    if verbose == True:
        print("encrypted_firmware plus iv:",  file_size)
        print("file_path:",file_path,"file_size:",file_size,"seq_num",file_size//2048)  
    init_packet,length = am.pack_firmware_transfer_init(avilink.AVILINK_COMPONENT_ID_APP,file_size,file_crc)  
    if verbose == True:
        print("firmware_transfer_init: ",init_packet)

    with serial.Serial(port_value, 460800) as ser:
        ser.write(init_packet)
        num_of_packets = file_size//2048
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
                #if verbose == True:
                    #print("debug: retrying init packet...")
            
        print("start transfering...")
        curr_seq_idx = 0
        percentage = 0
        while (curr_seq_idx+1) <num_of_packets:
            try:
                if curr_seq_idx/num_of_packets *100 > percentage:
                    # queue.put(curr_seq_idx/num_of_packets *100)
                    sendResponse(client,"[{0:.2f}%]".format(curr_seq_idx/num_of_packets *100))
                    percentage+=1
                    print("[{0:.2f}%]".format(curr_seq_idx/num_of_packets *100), end="\r")
            except Exception as e:
                print(e)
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
        sendResponse(client,"finish")
        print("Flashing time consumption:",time.time()-program_start_time,"s")
        f.close()
        encrypted_f.close()		
        
        if os.path.exists(file_path):
            os.remove(file_path)	
            time.sleep(1)
        
        os.system('sudo systemctl start mqtt_avicon.service')
        # queue.put("finish")


# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
    data = yaml.safe_load(file)

# Access the value on line 11 (/dev/ttyUSB1)
port_value = data['fc_info']['port']

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

def on_unsubscribe(client, userdata, mid, granted_qos):
    print("unsubcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')  

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')    

def on_message(client, userdata, message):

    topic_sub = str(message.topic)
    topic_info = topic_sub.split('/', 10)

    server_topic = '/'.join([topic_info[0], topic_info[1], topic_info[2]])
    # print('MQTT: ' , topic_sub,binascii.hexlify(message.payload))

    if server_topic == 'Security/system_info/time':
        client.server_latency = base.get_utc_time()-int(message.payload)
        client.server_alive = True

        # print('Server Time: ', int(message.payload) , 'Client Time: ',base.get_utc_time(), 'Latency: ', client.server_latency)
        return
    
   
    # FMU Commander
    if message.topic == 'Security/mqtt_server/'+mqtt_username+'/avilink/fmu_cmd/upgrade':
        print('MQTT: ' , message.payload)
        payload = message.payload.decode('utf-8')
        payload_info = json.loads(payload)
		
        pkg_type = payload_info["pkg_type"]
        pkg_id = payload_info["pkg_id"]

        if pkg_id == 'aviconUpgrade':
            upgrade_port = payload_info["upgrade_port"]
            upgrade_group = payload_info["upgrade_group"]
            upgrade_file = payload_info["upgrade_file"]
            
            sendResponse(client,"start")
            try:
                sub_process = Process(target=upgrade,args = (client,port_value,upgrade_group,upgrade_file))
                sub_process.start()
                #sendResponse(client,"finish")
            except Exception as e:
                print(e)
def on_disconnect(client, userdata, rc):
    print("disconnecting reason  "  +str(rc))
def on_connect(client, userdata, flags, rc):
    client.subscribe("Security/system_info/time")
    client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/fmu_cmd/upgrade/#")
    sendResponse(client,"on_connect")
mqtt_username = 'avicon'+data['fc_info']['displayserial36']
pw = data['fc_info']['coreserial36']

SYSTEM_CA = "/usr/lib/ssl/certs/ca-certificates.crt"

def set_tls(client, broker_cfg):
    # Trust is declared per broker in config.yaml, never inferred from the host
    # being an IP or a name: a local server may be reached by IP or mDNS and
    # still ship its own CA. Mirrors fmu-core/cmd/rb5/tls.go NewTLSConfig().
    host = broker_cfg.get('host')
    if broker_cfg.get('self_sign_certificate'):
        ca_path = broker_cfg.get('self_sign_certificate_path')
        if ca_path and os.path.isfile(ca_path):
            client.tls_set(ca_path)
            print('[tls %s] self-signed cert loaded from %s' % (host, ca_path))
        else:
            # fmu-core falls back to an empty CA pool here and connects anyway
            # because it sets InsecureSkipVerify; CERT_NONE is the paho equivalent.
            client.tls_set(cert_reqs=ssl.CERT_NONE)
            print('[tls %s] no usable CA at %r, verification disabled' % (host, ca_path))
        client.tls_insecure_set(True)
    else:
        client.tls_set(SYSTEM_CA)
        print('[tls %s] public CAs (system trust store)' % host)

server1 = data['mqtt']['host']
port1 = data['mqtt']['port']

# start mqtt service
mqtt_client1 = mqtt.Client(mqtt_username+"_avicon_upgrade")
mqtt_client1.username_pw_set(username=mqtt_username,password=pw)
set_tls(mqtt_client1, data['mqtt'])

mqtt_client1.on_message = on_message
mqtt_client1.on_connect = on_connect
mqtt_client1.on_disconnect = on_disconnect
mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.on_unsubscribe = on_unsubscribe
# connect in background with auto-retry, so an unreachable broker
# does not block or kill the other one
print(server1,port1,mqtt_username,pw)
mqtt_client1.reconnect_delay_set(min_delay=1, max_delay=30)
mqtt_client1.connect_async(server1, int(port1))

mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0 
mqtt_client1.tic = 0
mqtt_client1.toc = 0 

mqtt_client1.num_of_bytes = 0
mqtt_client1.rx_buffer = bytearray()

mqtt_client1.tic = base.get_utc_time()
print('Starting rounting fcu -> server')
mqtt_clients.append(mqtt_client1)
mqtt_client1.loop_start()

# second mqtt service: broker from config.yaml mqtt2, skipped when absent or same as server1
mqtt_client2 = None
mqtt2_config = data.get('mqtt2') or {}
server2 = mqtt2_config.get('host')
port2 = mqtt2_config.get('port', port1)
if server2 and server2 != server1 and mqtt2_config.get('enable', True):
    mqtt_client2 = mqtt.Client(mqtt_username+"_avicon_upgrade_2")
    mqtt_client2.username_pw_set(username=mqtt_username,password=pw)
    set_tls(mqtt_client2, mqtt2_config)
    mqtt_client2.on_message = on_message
    mqtt_client2.on_connect = on_connect
    mqtt_client2.on_disconnect = on_disconnect
    mqtt_client2.on_subscribe = on_subscribe
    mqtt_client2.on_unsubscribe = on_unsubscribe

    mqtt_client2.server_alive = True
    mqtt_client2.server_latency = 0
    mqtt_client2.tic = base.get_utc_time()
    mqtt_client2.toc = 0

    mqtt_client2.num_of_bytes = 0
    mqtt_client2.rx_buffer = bytearray()
    try:
        print(server2,port2,mqtt_username,pw)
        mqtt_client2.reconnect_delay_set(min_delay=1, max_delay=30)
        mqtt_client2.connect_async(server2, int(port2)) #connect to second broker
        mqtt_clients.append(mqtt_client2)
        mqtt_client2.loop_start()
    except Exception as e:
        print('mqtt2 broker connection failed: ', e)
        mqtt_client2 = None
def runtime(client):

    while True:
        time.sleep(1)
        # print(mqtt_username)            
        # client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/fmu_resp/upgrade", payload="1234444", qos=0, retain=False)

runtime(mqtt_client1)





                        

