"""DEPRECATED (2026-07-30) -- superseded by the fmu-core rb5 binary. Not deployed.

`mqtt_avicon.service` runs `shell/run_concurrent.sh`, which launches
`/home/avilon/fmu-core/cmd/rb5/rb5`; this script's invocation is commented out at
`run_concurrent.sh:11`.

It also wrote the FCU serials to config.ini (:311-323). fmu-core owns identity now:
it reads the serials from FCU packet-28 and persists them with `SaveOptions`
(`avicon_cmd_request_fc_ver_and_id.go:85-96`). Note the two disagree on
`displayserial10` scaling when `telemetry_code > 3` -- fmu-core writes it unscaled.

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

config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')
config['server']['dronenet']
print('123')

packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

packet_mq = avilink.AviLinkPacket()
avi_mq = avilink.Monitor()

def on_unsubscribe(client, userdata, mid, granted_qos):
    print("unsubcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')  

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')    

def rtk_correction_base_setting(rtk_base_info):
    print(rtk_base_info)

    os.system('sudo chmod u+x /home/avilon/fmc_rpi_scripts/configuration/configuration')
    # os.system('sudo systemctl restart mqtt_avicon.service')

    # apply avilon rtk station
    if rtk_base_info[0] != 'NA': # avilon rtk base name
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 2, rtk_base_info[0]+"\n")
        os.system('sudo systemctl stop ntrip_client.service')
        os.system('sudo systemctl start rtk_rover_correction.service')
        return
    else:
        os.system('sudo systemctl stop rtk_rover_correction.service')

    # apply ntrip
    if rtk_base_info[1] != 'NA': # ntrip username
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 3, rtk_base_info[1]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[2] != 'NA': # ntrip username
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 4, rtk_base_info[2]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[3] != 'NA': # ntrip username
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 5, rtk_base_info[3]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[4] != 'NA': # ntrip username
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 6, rtk_base_info[4]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[5] != 'NA': # ntrip username
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 7, rtk_base_info[5]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[6] != 'NA': # ntrip username
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 8, rtk_base_info[6]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[7] != 'NA': # ntrip username
        base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 9, rtk_base_info[7]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return
    os.system('sudo systemctl start ntrip_client.service')
    os.system('sudo systemctl stop rtk_rover_correction.service')

# def audio_control_setting(audio_control_info):
#     # print(audio_control_info)

#     os.system('sudo chmod u+x /home/avilon/fmc_rpi_scripts/configuration/configuration')
#     base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 48, "audio_control_type="+audio_control_info[0]+"\n")
#     base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 49, "audio_play_file="+audio_control_info[2]+"\n")

#     if audio_control_info[1] == 'start':
#         os.system('sudo systemctl restart video_player.service')
#     elif audio_control_info[1] == 'stop':
#         os.system('sudo systemctl stop video_player.service')
#     else:
#         print('Error audio control command.')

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
    
   
    # # FMU Commander
    # if message.topic == 'Security/mqtt_server/'+mqtt_username+'/avilink/fmu_cmd/curl_cmd':
    #     print('MQTT: ' , message.payload)
    #     os.system(message.payload)

    # avilink decoder
    client_topic = '/'.join([topic_info[0], topic_info[1], topic_info[2], topic_info[3]])
    if client_topic == 'Security/mqtt_server/'+mqtt_username+'/avilink':
        link_main_type =  topic_info[4]

        if link_main_type == 'file':
            # print('MQTT: ' , client_topic)
            link_file_type =  topic_info[5]
            if len(topic_info) > 6:  # audio file transfer
                link_file_name_action =  topic_info[6]
                link_file_name =  topic_info[7]
                
                if link_file_name_action == 'start':
                    print('MQTT: FILE TRANSFER Starting -> ' , link_file_type , '->', link_file_name)
                elif link_file_name_action == 'transfer':
                    print('MQTT: GOT FILE TRANSFER -> ' , link_file_type , '->', link_file_name)
                    # print(len(message.payload), binascii.hexlify(message.payload))
                    os.system(str('sudo chmod u+x /home/avilon/fmc_rpi_scripts/configuration/'+link_main_type+'/'+link_file_type+'/'+link_file_name))
                    f = open('/home/avilon/fmc_rpi_scripts/configuration/'+link_main_type+'/'+link_file_type+'/'+link_file_name, 'w+b')
                    f.write(message.payload)
                    f.close()
                elif link_file_name_action == 'end':
                    print('MQTT: FILE TRANSFER END -> ' , link_file_type , '->', link_file_name)
                    # response file tpye folder
                    arr = os.listdir('/home/avilon/fmc_rpi_scripts/configuration/file/'+link_file_type)
                    print("Audio File List: ",str(arr))
                    client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/"+str(link_main_type)+"/"+str(link_file_type), payload=str(arr), qos=0, retain=False)
          
            else : # audio file request

                # response file tpye folder
                arr = os.listdir('/home/avilon/fmc_rpi_scripts/configuration/file/'+link_file_type)
                print("Audio File List Req: ", str(arr))
                client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/"+str(link_main_type)+"/"+str(link_file_type), payload=str(arr), qos=0, retain=False)

        elif link_main_type == 'data':
            if len(message.payload) > 2100:
                print('MQTT PKT TOO BIG: ' , topic_info, len(message.payload))
                return

            link_data_type =  topic_info[5]
            if link_data_type == 'telemetry':
                if message.topic == 'Security/mqtt_server/'+mqtt_username+'/avilink/data/telemetry':
                    # decode message from app
                    for b in message.payload:
                        if avi.decode(packet,b) == True:
                            # print("print payload:", packet.payload)
                            if packet.op == avilink.AVILINK_OPERATION_COMMAND:
                                # print("print payload:", packet.id, packet.payload)
                                if packet.id == avilink.AVILINK_PING_LATENCY_PKT_ID:
                                    ack = avi.decode_ping_latency(packet)
                                    # send_buff, length = avi.pack_ping_latency_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,1)
                                    # client.rx_buffer += send_buff
                                    # client.num_of_bytes += length

                                # elif packet.id == avilink.AVILINK_SET_CAMERA_RESOLUTION_ID:
                                #     resolution, reserved1, reserved2, reset_cam = avi.decode_set_camera_resolution(packet)
                                #     camera_setting(resolution, reserved1, reserved2, reset_cam)
                                #     send_buff, length = avi.pack_set_camera_resolution_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,1)
                                #     client.rx_buffer += send_buff
                                #     client.num_of_bytes += length

                                elif packet.id == avilink.AVILINK_SET_RTK_CORRECTION_BASE_ID:
                                    rtk_base_info = packet.payload.decode("utf-8") .split(",")
                                    rtk_correction_base_setting(rtk_base_info)
                                    send_buff, length = avi.pack_set_rtk_correction_base_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,1)
                                    client.rx_buffer += send_buff
                                    client.num_of_bytes += length

                                # elif packet.id == avilink.AVILINK_SET_AUDIO_CONTROL_ID:
                                #     audio_control_info = packet.payload.decode("utf-8") .split(",")
                                #     audio_control_setting(audio_control_info)

                                #     send_buff, length = avi.pack_set_audio_control_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,1)
                                #     client.rx_buffer += send_buff
                                #     client.num_of_bytes += length

                            elif packet.op == avilink.AVILINK_OPERATION_RESPONSE:
                                pass
                            elif packet.op == avilink.AVILINK_OPERATION_BROADCAST:
                                pass
                        
                    # pass through to FCU
                    if config['fmu_info']['unix'] == 'unix_udp':
                        udp_client1.sendall(message.payload)
                    else:
                        udp_client1.sendto(message.payload,udp_client1_address)

    else:
        print("unknown message topic: ", message.topic)

# # start serial port service
# os.system('systemctl stop serial_port.service')
# os.system('sudo systemctl restart  serial_port.service')
# time.sleep(2)

with serial.Serial(config['fmu_info']['avicon_port'], 460800) as ser:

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

with open('/home/avilon/fmc_rpi_scripts/config.ini', 'w') as configfile:
    config.write(configfile)

qmmf_streaming_path = '/home/avilon/camera-app/cmd/rb5/config.yaml'
base.replace_line(qmmf_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(qmmf_streaming_path, 6, "  host: "+ config['server']['media-dronenet']+"\n")
base.replace_line(qmmf_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(qmmf_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(qmmf_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(qmmf_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
v4l2_streaming_path = '/home/avilon/camera-app-v4l2/cmd/rb5/config.yaml'
base.replace_line(v4l2_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"-2\n")
base.replace_line(v4l2_streaming_path, 6, "  host: "+ config['server']['media-dronenet']+"\n")
base.replace_line(v4l2_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"-2\n")
base.replace_line(v4l2_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(v4l2_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(v4l2_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
itl612_streaming_path = '/home/avilon/camera-app-itl612/cmd/rb5/config.yaml'
base.replace_line(v4l2_streaming_path, 5, "  userID: "+ config['fc_info']['displaySerial10']+"-2\n")
base.replace_line(v4l2_streaming_path, 6, "  host: "+ config['server']['media-dronenet']+"\n")
base.replace_line(v4l2_streaming_path, 7, "  displayName: "+ config['fc_info']['displaySerial10']+"-2\n")
base.replace_line(v4l2_streaming_path, 8, "  room: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(v4l2_streaming_path, 9, "  secret: "+ config['fc_info']['displaySerial10']+"\n")
base.replace_line(v4l2_streaming_path, 10, "  pin: "+ config['fc_info']['displaySerial10']+"\n")
os.system('systemctl start qmmf_streaming.service')
os.system('systemctl start v4l2_streaming.service')
os.system('systemctl start fmu_control.service')

os.system('sudo chmod u+x /home/avilon/fmc_rpi_scripts/configuration/configuration')
# base10 core id
base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 27, str(core_id_int)+"\n")
# base36 core id
base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 28, base.base36encode(core_id_int)+"\n")
# base10 display id
if config['fmu_info'].getint('telemetry_code') > 3:
    base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 29, str(int(display_id_int/100000))+"\n")
else:
    base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 29, str(int(display_id_int))+"\n")

# base36 display id
base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 30, base.base36encode(display_id_int)+"\n")
base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 31, firmware_ver_str+"\n")
base.replace_line('/home/avilon/fmc_rpi_scripts/configuration/configuration', 32, boot_ver_str+"\n")


# start internal commmunication service
if config['fmu_info']['unix'] == 'unix_udp':
    #create mqtt avicon udp rx
    server_address = '/home/avilon/fmc_rpi_scripts/configuration/mqtt_avicon_server'
    # Make sure the socket does not already exist
    try:
        os.unlink(server_address)
    except OSError:
        if os.path.exists(server_address):
            raise
    
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.bind(server_address)
    
    time.sleep(1)
    
    #create mqtt avicon tx to serial port
    udp_client1 = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    udp_client1_address = '/home/avilon/fmc_rpi_scripts/configuration/serial_server'
    try:
        udp_client1.connect(udp_client1_address)
    except socket.error as msg:
        print(msg)
        sys.exit(1)
    print('connecting to {}'.format(udp_client1_address))
else:
    #create internal internet udp socket
    serial_port_addr = 10000
    mqtt_avicon_addr = 10001
    avision_addr = 10002
    #CREATE MQTT AVICON SERVICE RX
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_address = ('localhost', mqtt_avicon_addr)
    sock.bind(server_address)
    
    #CREATE MQTT AVICON TO SERIAL PORT TX
    udp_client1 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_client1_address = ('localhost', serial_port_addr)
    
uav_type = 0
if uav_type == 0 or uav_type == 1: # heli and drone series
   mqtt_username = 'avicon'+base.base36encode(display_id_int)
   print("Recognize device as Drone series",mqtt_username)

elif uav_type == 2: # rover series
   mqtt_username = 'rovicon'+base.base36encode(display_id_int)
   print("Recognize device as Rover series",mqtt_username)

elif uav_type == 3: # landing_platform  series
   mqtt_username = 'landing_platform'+base.base36encode(display_id_int)
   print("Recognize device as landing_platform series",mqtt_username)
   
def on_disconnect(client, userdata, rc):
    print("disconnecting reason  "  +str(rc))
    if rc == 1:
        print("MQTT Internet Lost")
        # os.system('sudo systemctl restart mqtt_avicon.service') 
        
def on_connect(client, userdata, flags, rc):
    client.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/#")
    # mqtt_client1.subscribe("Security/landing_platform")
    client.subscribe("Security/system_info/time")


# start mqtt service
mqtt_client1 = mqtt.Client(mqtt_username)
mqtt_client1.username_pw_set(username=mqtt_username,password=base.base36encode(core_id_int))
mqtt_client1.tls_set(config['server']['certificates'])
mqtt_client1.tls_insecure_set(True)
mqtt_client1.on_message = on_message
mqtt_client1.on_connect = on_connect
mqtt_client1.on_disconnect = on_disconnect
mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.on_unsubscribe = on_unsubscribe


ret = {"name":"device_lwt", 
		"pkg_id":"device_lwt", 
		"pkg_type":"req",
		"timestamp":"",
		"serail":" ",
		"online":""}
ret['timestamp'] = base.get_utc_time()
ret['serail'] = mqtt_username

# Tell server device is offline now
ret['online'] = 0
offline_msg = json.dumps(ret)
mqtt_client1.will_set(topic = "Security/"+mqtt_username+"/mqtt_server/avilink/will", payload = offline_msg , qos = 2, retain = True)
try:
    server = config['server']['dronenet']
    port = config['server'].getint('dronenet-port')
    print(server,port)
    mqtt_client1.connect(server, port,keepalive=5) #connect to broker
except:
    time.sleep(2)
    print('connection failed')
    exit()

# Tell server device is online now
ret['online'] = 1
online_msg = json.dumps(ret)
mqtt_client1.publish(topic = "Security/"+mqtt_username+"/mqtt_server/avilink/will", payload =online_msg , qos = 2, retain = True)

mqtt_client1.loop_start()
mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0 
mqtt_client1.tic = 0
mqtt_client1.toc = 0 

mqtt_client1.num_of_bytes = 0
mqtt_client1.rx_buffer = bytearray()

mqtt_client1.tic = base.get_utc_time()
print('Starting rounting fcu -> server')


atexit.register(on_disconnect)
def listening_from_clients(client):

    while True:
        # receive from cam and mqtt_avicon
        rx_byte, address = sock.recvfrom(1000) 
        client.rx_buffer += rx_byte
        client.num_of_bytes += len(rx_byte)

        for b in rx_byte:
            if avi_mq.decode(packet_mq,b) == True:
                if packet_mq.op == avilink.AVILINK_OPERATION_COMMAND:
                    if packet_mq.id == avilink.AVILINK_CMD_SHUTTER_CONTROL_ID:
                        print('got shutter',datetime.datetime.now())
                        
                    pass
                elif packet_mq.op == avilink.AVILINK_OPERATION_RESPONSE:
                    pass
                elif packet_mq.op == avilink.AVILINK_OPERATION_BROADCAST:
                    if packet_mq.id == avilink.AVILINK_LINK_ATTITUDE_DATA_ID:
                        roll,pitch,yaw  = avi_mq.decode_attitude_data(packet_mq)
                    pass

        if client.num_of_bytes >= 1000 :
            # print(client.num_of_bytes)
            # print(binascii.hexlify(client.rx_buffer))

            client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/data/telemetry", payload=client.rx_buffer, qos=0, retain=False)
            client.rx_buffer = bytearray()
            client.num_of_bytes = 0


        # internet_lost_handle
        client.toc = base.get_utc_time()
        if (client.toc - client.tic) > 25000: 
            # check internet or server every 20s
            # because ffmpeg reconnect time = 4s
            client.tic = base.get_utc_time()
            # if not mqtt_client1.server_alive:
            #     print('server_timout or dead or internet lost')
            # client.server_alive = False


listening_from_clients(mqtt_client1)




                        
    
