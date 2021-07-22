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
from struct import *
import RPi.GPIO as GPIO
import atexit
from numpy import base_repr

#GPIO0 -> MQ
#GPIO1 -> CM
#GPIO2 -> DATA IN
#GPIO3 -> DATA OUT

conf = configuration.avicon_computer()
packet = avilink.AviLinkPacket()
avi = avilink.Monitor()

# os.system('sudo systemctl restart video_streaming_webcam.service')
# os.system('sudo systemctl restart video_streaming.service')

GPIO.setmode(GPIO.BCM)
GPIO_PIN_CM = 1
GPIO.setup(GPIO_PIN_CM,GPIO.OUT)
GPIO.output(GPIO_PIN_CM, False)
GPIO_PIN_CM = 12
GPIO.setup(GPIO_PIN_CM,GPIO.OUT)
GPIO.output(GPIO_PIN_CM, False)

GPIO.setmode(GPIO.BCM)
GPIO_PIN_MQ = 0
GPIO.setup(GPIO_PIN_MQ,GPIO.OUT)
GPIO.output(GPIO_PIN_MQ, False)
GPIO_PIN_MQ = 17
GPIO.setup(GPIO_PIN_MQ,GPIO.OUT)
GPIO.output(GPIO_PIN_MQ, False)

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

def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

def on_subscribe(client, userdata, mid, granted_qos):
    GPIO_PIN_CM = 1
    GPIO.output(GPIO_PIN_CM, True)
    GPIO_PIN_CM = 12
    GPIO.output(GPIO_PIN_CM, True)
    print("subcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')    
    
                        
def rtk_correction_base_setting(rtk_base_info):
    print(rtk_base_info)

    os.system('sudo chmod u+x /dev/shm/configuration/configuration')
    # os.system('sudo systemctl restart mqtt_avicon.service')

    # apply avilon rtk station
    if rtk_base_info[0] != 'NA': # avilon rtk base name
        replace_line('/dev/shm/configuration/configuration', 2, rtk_base_info[0]+"\n")
        os.system('sudo systemctl stop ntrip_client.service')
        os.system('sudo systemctl start rtk_rover_correction.service')
        return
    else:
        os.system('sudo systemctl stop rtk_rover_correction.service')

    # apply ntrip
    if rtk_base_info[1] != 'NA': # ntrip username
        replace_line('/dev/shm/configuration/configuration', 3, rtk_base_info[1]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[2] != 'NA': # ntrip username
        replace_line('/dev/shm/configuration/configuration', 4, rtk_base_info[2]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[3] != 'NA': # ntrip username
        replace_line('/dev/shm/configuration/configuration', 5, rtk_base_info[3]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[4] != 'NA': # ntrip username
        replace_line('/dev/shm/configuration/configuration', 6, rtk_base_info[4]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[5] != 'NA': # ntrip username
        replace_line('/dev/shm/configuration/configuration', 7, rtk_base_info[5]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[6] != 'NA': # ntrip username
        replace_line('/dev/shm/configuration/configuration', 8, rtk_base_info[6]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return

    if rtk_base_info[7] != 'NA': # ntrip username
        replace_line('/dev/shm/configuration/configuration', 9, rtk_base_info[7]+"\n")
    else:
        os.system('sudo systemctl stop ntrip_client.service')
        return
    os.system('sudo systemctl start ntrip_client.service')
    os.system('sudo systemctl stop rtk_rover_correction.service')

def audio_control_setting(audio_control_info):
    # print(audio_control_info)

    os.system('sudo chmod u+x /dev/shm/configuration/configuration')
    replace_line('/dev/shm/configuration/configuration', 48, "audio_control_type="+audio_control_info[0]+"\n")
    replace_line('/dev/shm/configuration/configuration', 49, "audio_play_file="+audio_control_info[2]+"\n")

    if audio_control_info[1] == 'start':
        os.system('sudo systemctl restart video_player.service')
    elif audio_control_info[1] == 'stop':
        os.system('sudo systemctl stop video_player.service')
    else:
        print('Error audio control command.')



def camera_setting(resolution, sub_cam_control, reserved2, reset_cam):

    # webrtc resolution setting
    print(resolution)
    os.system('sudo chmod u+x /dev/shm/configuration/configuration')
    if resolution == 0:
        replace_line('/dev/shm/configuration/configuration', 38, '30\n')
        replace_line('/dev/shm/configuration/configuration', 39, '1080\n')
        replace_line('/dev/shm/configuration/configuration', 41, '1500000\n')
        os.system('sudo systemctl restart webrtc_streaming.service')
    elif resolution ==1:
        replace_line('/dev/shm/configuration/configuration', 38, '60\n')
        replace_line('/dev/shm/configuration/configuration', 39, '720\n')
        replace_line('/dev/shm/configuration/configuration', 41, '1000000\n')
        os.system('sudo systemctl restart webrtc_streaming.service')
    elif resolution ==2:
        replace_line('/dev/shm/configuration/configuration', 38, '60\n')
        replace_line('/dev/shm/configuration/configuration', 39, '480\n')
        replace_line('/dev/shm/configuration/configuration', 41, '1000000\n')
        os.system('sudo systemctl restart webrtc_streaming.service')
    elif resolution ==3:
        replace_line('/dev/shm/configuration/configuration', 38, '60\n')
        replace_line('/dev/shm/configuration/configuration', 39, '4801\n')
        replace_line('/dev/shm/configuration/configuration', 41, '1000000\n')
        os.system('sudo systemctl restart webrtc_streaming.service')      
    elif resolution ==4:
        replace_line('/dev/shm/configuration/configuration', 38, '0\n')
        replace_line('/dev/shm/configuration/configuration', 39, '0\n')
        os.system('sudo systemctl stop webrtc_streaming.service')     
    elif resolution == 0xff:
        print('Main Camera Do nothing')


    if sub_cam_control == 0:
        os.system('sudo systemctl stop video_streaming_webcam.service')
    elif sub_cam_control == 1:
        os.system('sudo systemctl start video_streaming_webcam.service')
    elif sub_cam_control == 2:
        os.system('sudo systemctl restart video_streaming_webcam.service')
    elif sub_cam_control == 0xff:
        print('Subcamera Do nothing')
    # rtmp resolution setting
    # 0: 1920x1080 partial
    # 1: 1440x1080 partial
    # 2: 1640x1324 full
    # 3: 1280x720 full
    # 4: 640x480 full

    # if resolution == 0:
    #     replace_line('/dev/shm/configuration/configuration', 12, '-w 1640\n')
    #     replace_line('/dev/shm/configuration/configuration', 13, '-h 1232\n')
    # elif resolution ==1:
    #     replace_line('/dev/shm/configuration/configuration', 12, '-w 1440\n')
    #     replace_line('/dev/shm/configuration/configuration', 13, '-h 1080\n')
    # elif resolution ==2:
    #     replace_line('/dev/shm/configuration/configuration', 12, '-w 1280\n')
    #     replace_line('/dev/shm/configuration/configuration', 13, '-h 960\n')
    # elif resolution ==3:
    #     replace_line('/dev/shm/configuration/configuration', 12, '-w 960\n')
    #     replace_line('/dev/shm/configuration/configuration', 13, '-h 720\n')
    # elif resolution ==4:
    #     replace_line('/dev/shm/configuration/configuration', 12, '-w 640\n')
    #     replace_line('/dev/shm/configuration/configuration', 13, '-h 480\n')
    # elif resolution ==5:
    #     replace_line('/dev/shm/configuration/configuration', 12, '-w 320\n')
    #     replace_line('/dev/shm/configuration/configuration', 13, '-h 240\n')
    # os.system('sudo systemctl restart video_streaming.service')

    # reset camera
    # 0: NONE
    # 1: RGB
    # 2: THERMAL
    # 3: BOTH
    if reset_cam ==1:
        os.system('sudo systemctl restart webrtc_streaming.service')
    elif reset_cam ==2:
        os.system('sudo systemctl restart video_streaming_webcam.service')
    elif reset_cam ==3:
        os.system('sudo systemctl restart video_streaming_webcam.service')
        os.system('sudo systemctl restart webrtc_streaming.service')

def replace_line(file_name, line_num, text):
    lines = open(file_name, 'r').readlines()
    lines[line_num] = text
    out = open(file_name, 'w+')
    out.writelines(lines)
    out.close()

def on_message(client, userdata, message):

    topic_sub = str(message.topic)
    topic_info = topic_sub.split('/', 10)

    server_topic = '/'.join([topic_info[0], topic_info[1], topic_info[2]])
    # print('MQTT: ' , server_topic)
    if server_topic == 'Security/system_info/time':
        client.server_latency = get_utc_time()-int(message.payload)
        client.server_alive = True

        print('Server Time: ', int(message.payload) , 'Client Time: ',get_utc_time(), 'Latency: ', client.server_latency)
        return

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
                    os.system(str('sudo chmod u+x /dev/shm/configuration/'+link_main_type+'/'+link_file_type+'/'+link_file_name))
                    f = open('/dev/shm/configuration/'+link_main_type+'/'+link_file_type+'/'+link_file_name, 'w+b')
                    f.write(message.payload)
                    f.close()
                elif link_file_name_action == 'end':
                    print('MQTT: FILE TRANSFER END -> ' , link_file_type , '->', link_file_name)
                    # response file tpye folder
                    arr = os.listdir('/dev/shm/configuration/file/'+link_file_type)
                    print("Audio File List: ",str(arr))
                    client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/"+str(link_main_type)+"/"+str(link_file_type), payload=str(arr), qos=0, retain=False)
          
            else : # audio file request

                # response file tpye folder
                arr = os.listdir('/dev/shm/configuration/file/'+link_file_type)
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

                                elif packet.id == avilink.AVILINK_SET_CAMERA_RESOLUTION_ID:
                                    resolution, reserved1, reserved2, reset_cam = avi.decode_set_camera_resolution(packet)
                                    camera_setting(resolution, reserved1, reserved2, reset_cam)
                                    send_buff, length = avi.pack_set_camera_resolution_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,1)
                                    client.rx_buffer += send_buff
                                    client.num_of_bytes += length

                                elif packet.id == avilink.AVILINK_SET_RTK_CORRECTION_BASE_ID:
                                    rtk_base_info = packet.payload.decode("utf-8") .split(",")
                                    rtk_correction_base_setting(rtk_base_info)
                                    send_buff, length = avi.pack_set_rtk_correction_base_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,1)
                                    client.rx_buffer += send_buff
                                    client.num_of_bytes += length

                                elif packet.id == avilink.AVILINK_SET_AUDIO_CONTROL_ID:
                                    audio_control_info = packet.payload.decode("utf-8") .split(",")
                                    audio_control_setting(audio_control_info)

                                    send_buff, length = avi.pack_set_audio_control_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,1)
                                    client.rx_buffer += send_buff
                                    client.num_of_bytes += length

                            elif packet.op == avilink.AVILINK_OPERATION_RESPONSE:
                                pass
                            elif packet.op == avilink.AVILINK_OPERATION_BROADCAST:
                                pass
                        
                    # pass through to FCU
                    if conf.is_unix_udp:
                        udp_client1.sendall(message.payload)
                    else:
                        udp_client1.sendto(message.payload,udp_client1_address)

    else:
        print("unknown message topic: ", message.topic)

# start serial port service
os.system('sudo systemctl restart serial_port.service')
time.sleep(1)

with serial.Serial('/dev/ttyS0', 460800) as ser:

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
                        

                        firmware_ver_str  = firmware_ver.decode('utf-8')
                        boot_ver_str  = boot_ver.decode('utf-8')

                        print("firmware_ver:",firmware_ver_str )
                        print("boot ver:",boot_ver_str)
                        
                        display_id_int  = int.from_bytes( display_id, byteorder='little', signed=False )
                        core_id_int  = int.from_bytes( core_id, byteorder='little', signed=False )
                        print("order is LSB")
                        print("core id(hex):", hex(core_id_int),"len:",len(core_id))
                        print("core id(base10):", core_id_int)
                        print("core id(base36):", base36encode(core_id_int))
                        print("core id(base36 numpy)", base_repr(core_id_int, 36))
                        print("display id(hex):", hex(display_id_int),"len:",len(display_id))
                        print("display id(base10):", display_id_int)
                        print("display id(base36):", base36encode(display_id_int))
                        print("display id(numpy base36):", base_repr(display_id_int, 36))


                        got_fc_ver_resp = True

                


# start internal commmunication service
if conf.is_unix_udp:
    #create mqtt avicon udp rx
    server_address = '/dev/shm/configuration/mqtt_avicon_server'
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
    udp_client1_address = '/dev/shm/configuration/serial_server'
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


os.system('sudo chmod u+x /dev/shm/configuration/configuration')
# base10 core id
replace_line('/dev/shm/configuration/configuration', 27, str(core_id_int)+"\n")
# base36 core id
replace_line('/dev/shm/configuration/configuration', 28, base36encode(core_id_int)+"\n")
# base10 display id

if conf.version_code >= 3:
    replace_line('/dev/shm/configuration/configuration', 29, str(int(display_id_int/100000))+"\n")
else:
    replace_line('/dev/shm/configuration/configuration', 29, str(int(display_id_int))+"\n")

# base36 display id
replace_line('/dev/shm/configuration/configuration', 30, base36encode(display_id_int)+"\n")
replace_line('/dev/shm/configuration/configuration', 31, firmware_ver_str+"\n")
replace_line('/dev/shm/configuration/configuration', 32, boot_ver_str+"\n")
# # webrtc room id
# replace_line('/dev/shm/configuration/configuration', 31, str(core_id_int)[0:9]+"\n")
# print(str(core_id_int)[0:9])

if uav_type == 0 or uav_type == 1: # heli and drone series
   mqtt_username = 'avicon'+base36encode(display_id_int)
   print("Recognize device as Drone series")

elif uav_type == 2: # rover series
   mqtt_username = 'rovicon'+base36encode(display_id_int)
   print("Recognize device as Rover series")

elif uav_type == 3: # landing_platform  series
   mqtt_username = 'landing_platform'+base36encode(display_id_int)
   print("Recognize device as landing_platform series")
   
replace_line('/dev/shm/configuration/configuration', 0, mqtt_username+"\n")

os.system('sudo ntpdate -u "in.pool.ntp.org" ')
# start mqtt service
mqtt_client1 = mqtt.Client(mqtt_username)
mqtt_client1.username_pw_set(username=mqtt_username,password=base36encode(core_id_int))
# mqtt_client1.tls_set('/home/pi/fmc_rpi_scripts/key/'+conf.broker_address+'.crt')
# mqtt_client1.tls_set('/home/pi/fmc_rpi_scripts/key/isrgrootx1.pem')
mqtt_client1.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
mqtt_client1.on_message = on_message
mqtt_client1.on_subscribe = on_subscribe
try:
    mqtt_client1.connect(conf.broker_address, conf.port,keepalive=20) #connect to broker
except:
    time.sleep(10)
    os.system('sudo systemctl restart mqtt_avicon.service')
    print('connection failed')

mqtt_client1.subscribe("Security/mqtt_server/"+mqtt_username+"/avilink/#")
# mqtt_client1.subscribe("Security/landing_platform")
mqtt_client1.subscribe("Security/system_info/time")

mqtt_client1.loop_start()
mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0 
mqtt_client1.tic = 0
mqtt_client1.toc = 0 

mqtt_client1.num_of_bytes = 0
mqtt_client1.rx_buffer = bytearray()

mqtt_client1.tic = get_utc_time()
print('Starting rounting fcu -> server')



def cleanup_function():

    GPIO_PIN_CM = 1
    GPIO.output(GPIO_PIN_CM, False)
    GPIO_PIN_CM = 12
    GPIO.output(GPIO_PIN_CM, False)

    GPIO_PIN_CM = 0
    GPIO.output(GPIO_PIN_MQ, False)
    GPIO_PIN_CM = 17
    GPIO.output(GPIO_PIN_MQ, False)

atexit.register(cleanup_function)


def listening_from_clients(client):
    avi2 = avilink.Monitor()
    packet2 = avilink.AviLinkPacket()
    
    # os.system('sudo ntpdate -u "in.pool.ntp.org"') 
    # os.system('sudo /etc/init.d/ntp restart')  

    while True:
        # receive from cam and mqtt_avicon
        for i in range(0, 1200):
            rx_byte, address = sock.recvfrom(5200) 
            client.rx_buffer += rx_byte
            # rx_buffer.append(int.from_bytes(rx_byte, byteorder='little', signed=False))
            client.num_of_bytes += len(rx_byte)


        if client.num_of_bytes >= 1200 - 1:
            # print(client.num_of_bytes)
            # print(binascii.hexlify(client.rx_buffer))

            for b in client.rx_buffer:
                # print(binascii.hexlify(rx_byte))
                if avi2.decode(packet2,b) == True:
                    # print("print payload:", packet2.payload)
                    if packet2.op == avilink.AVILINK_OPERATION_COMMAND:
                        if packet2.id == avilink.AVILINK_COMPUTER_MODULE_CONTROL:
                            control_type = avi2.decode_computer_module_control(packet2)
                            print("print AVILINK_COMPUTER_MODULE_CONTROL:", control_type[0])
                            # print("print 2333333333333333:")
                            # if control_type[0] == 1:
                            #     print("print 1111111111111111111111111111111111111:")
                            os.system('sudo systemctl restart mqtt_avicon.service')
                            os.system('sudo systemctl stop serial_port.service')
                            # elif control_type[0] == 2:
                            #     print("print 22222222222222222222222222222222:")
                            #     # os.system('sudo systemctl restart deploy.service')
                            #     os.system('sudo systemctl restart mqtt_avicon.service')
                            #     os.system('sudo systemctl restart serial_port.service')

                        pass
                    elif packet2.op == avilink.AVILINK_OPERATION_RESPONSE:
                        pass
                    elif packet2.op == avilink.AVILINK_OPERATION_BROADCAST:
                        pass

            GPIO_PIN_MQ = 0
            GPIO.output(GPIO_PIN_MQ, True)
            GPIO_PIN_MQ = 17
            GPIO.output(GPIO_PIN_MQ, True)

            client.publish(topic="Security/"+mqtt_username+"/mqtt_server/avilink/data/telemetry", payload=client.rx_buffer, qos=0, retain=False)
            client.rx_buffer = bytearray()
            client.num_of_bytes = 0

        # internet_lost_handle
        client.toc = get_utc_time()
        if (client.toc - client.tic) > 200000: 
            # check internet or server every 20s
            # because ffmpeg reconnect time = 4s
            client.tic = get_utc_time()
            if not mqtt_client1.server_alive:
                GPIO_PIN_MQ = 0
                GPIO.output(GPIO_PIN_MQ, False)
                GPIO_PIN_MQ = 17
                GPIO.output(GPIO_PIN_MQ, False)
                
                print('server_timout or dead or internet lost')
                # os.system('sudo systemctl restart video_streaming_webcam.service')
                # os.system('sudo systemctl restart video_streaming.service')
                # os.system('sudo systemctl restart avision.service')
                # os.system('sudo systemctl stop webrtc_streaming.service')
                os.system('sudo systemctl restart mqtt_avicon.service')
            client.server_alive = False


listening_from_clients(mqtt_client1)




                        
