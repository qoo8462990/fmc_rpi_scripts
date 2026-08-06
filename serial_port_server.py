"""DEPRECATED (2026-07-30) -- superseded by the fmu-core rb5 binary. Not deployed.

`serial_port.service` is commented out of `service/deploy.sh:47-52`, and this
script's invocation is commented out at `shell/run_concurrent.sh:12`.

It also wrote IMEI/CIMI/cellular to config.ini (:284-293, :598-603). fmu-core owns
those now: it probes the modem at `main.go:517-561` and persists the values via the
packet-28 `SaveOptions` path. Imports `wwan`, which is deprecated too.

Reads `[server]` from config.ini, which config_templates/conf_template.ini no
longer ships -- brokers, TLS trust and the media host now live in fmu-core's
config.yaml. On a freshly provisioned unit those reads raise KeyError; a device
provisioned before that change keeps its [server] section, so it still runs
there. Do not revive this without porting it to config.yaml first. See
doc/decisions/20260729-rb5-config-single-source-of-truth.md.
"""

import os
import paho.mqtt.client as mqtt
import socket
import sys
import binascii
import time
import serial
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
import wwan
import configparser
import io
import subprocess
import ast
import json
import re


IMEI_TRY_TIME = 10
CIMI_TRY_TIME = 10

avi = avilink.Monitor() 
packet = avilink.AviLinkPacket()

config = configparser.ConfigParser()
config.read('/home/avilon/fmc_rpi_scripts/config.ini')
config['server']['dronenet']
# start internal commmunication service
if config['fmu_info']['unix'] == 'unix_udp':

    # Create serial port rx
    server_address = '/home/avilon/fmc_rpi_scripts/configuration/serial_server'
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
    
    # serial port tx to mqtt avicon 
    client1 = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    client1_address = '/home/avilon/fmc_rpi_scripts/configuration/mqtt_avicon_server'
    try:
        client1.connect(client1_address)
    except socket.error as msg:
        print(msg)
        sys.exit(1)
    print('connecting to {}'.format(client1_address))
else:
    #create internal internet udp socket
    serial_port_addr = 10000
    mqtt_avicon_addr = 10001
    avision_addr = 10002
    #CREATE SERIAL PORT SERVICE RX
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_address = ('localhost', serial_port_addr)
    sock.bind(server_address)
    
    #CREATE SERIAL PORT TO MQTT AVICON TX
    client1 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    client1_address = ('localhost', mqtt_avicon_addr)

while True:
    try:
        print("trying to open serial port..")
        ser = serial.Serial(port = config['fmu_info']['avicon_port'], baudrate = 460800, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)
        break;
    except serial.SerialException:
        print("retrying...")

def listening_from_clients():

    while True:
        # receive from cam and mqtt_avicon
        message, address = sock.recvfrom(5200)
        # print("ip:",address,"data:", binascii.hexlify(message))
        try:
            ser.write(message)
        except serial.SerialException:
            print("serial error")

def server_send_to_client():
  
    rx_buffer = bytearray()
    while True: 
        # receive from fcu serial port to mqtt_avicon
        try:
            rx_byte = int.from_bytes(ser.read(), byteorder='little', signed=False)
            rx_buffer.append(rx_byte);

            if config['fmu_info']['unix'] == 'unix_udp':
                client1.sendall(rx_buffer)
                # print(binascii.hexlify(rx_buffer))
            else:
                client1.sendto(rx_buffer, client1_address)
                # print(binascii.hexlify(rx_buffer))
            rx_buffer = bytearray()

        except serial.SerialException:
            print("serial error")


def serial_ethernet_sending():

    tic = 0
    toc = 0
    fmu_rounting_device ='1111'
    core_id_36 ='2222'
    display_id_36 ='3333'
    firmware_ver_str ='4444'
    boot_ver_str ='55555'

    if fmu_rounting_device[0][0:16] == "landing_platform":
        component_id = avilink.AVILINK_COMPONENT_ID_Landing_Platform
    else:
        component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER

    while True:
        # internet_lost_handle
        toc = base.get_utc_time()
        if (toc - tic) > 10000: 
            print('ethernet send out')
            tic =  base.get_utc_time()
            
def serial_wifi_sending():
    # stop 4g service
    # os.system('sudo systemctl stop 4g_online.service')


    # check wireless interface address
    addrs = psutil.net_if_addrs()
    if_addrs = sorted(addrs.keys())

    wireless_interface ='N/A'
    for addr in if_addrs:
        if addr[0:2] == 'wl':
            wireless_interface = addr
            # enhace wifi power
            # os.system('iwconfig '+wireless_interface+' txpower 30')
            print('wireless interface address: ',addr)
            break

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    print(s.getsockname()[0])
    ip = s.getsockname()[0]
    tic = 0
    toc = 0
    # f=open('/home/avilon/fmc_rpi_scripts/configuration/configuration')
    # lines=f.readlines()
    # fmu_rounting_device = lines[0].split('\n')
    # core_id_36 = lines[28].split('\n')
    # display_id_36 = lines[30].split('\n')
    # firmware_ver_str = lines[31].split('\n')
    # boot_ver_str = lines[32].split('\n')

    # if fmu_rounting_device[0][0:16] == "landing_platform":
    #     component_id = avilink.AVILINK_COMPONENT_ID_Landing_Platform
    # else:
    component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER

    result = subprocess.Popen("iw dev wlan0 link | grep 'SSID:'", shell=True, stdout=subprocess.PIPE)
    ssid =  result.stdout.read().decode('utf-8').split(":")
    grep = "iw wlan0 station dump -v | grep 'signal:'"
    print(grep)

    # create internet status mqtt service
    usrname = 'avicon'+config['fc_info']['displayserial36']
    pw = config['fc_info']['coreserial36']
    mq_client = mqtt.Client(usrname+"_internet_statys")
    mq_client.username_pw_set(username=usrname,password=pw)
    mq_client.tls_set(config['server']['certificates'])
    mq_client.tls_insecure_set(True)
    try:
        server = config['server']['dronenet']
        port = config['server'].getint('dronenet-port')
        print(server,port)
        mq_client.connect(server, port) #connect to broker
    except:
        time.sleep(10)
        print('connection failed')
    mq_client.loop_start()

    while True:
        time.sleep(1)
        try:
            result = subprocess.Popen(grep, shell=True, stdout=subprocess.PIPE)
            sig = result.stdout.read().decode('utf-8')
            # print(sig)
            Srssi = re.findall(r'\b\d+\b', str(sig))
            # print(Srssi)
            rssi = int(Srssi[0])
            temp = base.measure_temp()
            print(rssi,temp)

            send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                    base.convertIpToInt(ip),  # uint32 ip
                                                    0,                        # type = 0 is wifi mode
                                                    rssi,                     # wifi rssi
                                                    0,                        # reserved
                                                    temp)                     # fmu temperature  
                        # route internet status to flight control
            ser.write(send_buff)

            send_buff, length = avi.pack_computer_module_status_pkt(component_id,
                                            config['fmu_info']['version'],
                                            "avicon avilon 5G dev", # need to change
                                            config['fmu_info']['IMEI'],
                                            config['fmu_info']['cellular'],
                                            temp,
                                            config['fc_info']['firmwarever'],
                                            config['fc_info']['bootver'],
                                            config['fc_info']['coreserial36'],
                                            config['fc_info']['displayserial36'])
            mq_client.publish(topic="Security/"+usrname+"/mqtt_server/avilink/fmu_resp/computer_status", payload=send_buff, qos=0, retain=False)
            if config['fmu_info']['unix'] == 'unix_udp':
                client1.sendall(send_buff)
            else:
                client1.sendto(send_buff, client1_address)

            
        except:
            print('wlan0 error')

def serial_4g_send_at():
    while True:
        try:
            serial_usb.write(bytes(b'AT+CSQ\r'))
            time.sleep(1)
            serial_usb.write(bytes(b'AT+CPIN?\r'))
            time.sleep(1)
            serial_usb.write(bytes(b'AT+QENG="servingcell"\r'))
            time.sleep(1)
            serial_usb.write(bytes(b'AT+QTEMP"\r'))
            time.sleep(1)
            
        except SerialException:
            print('serial error')

def serial_4g_receive():

    rx_buffer = bytearray()

    # set echo mode
    try_times = 0
    serial_usb.flush()
    serial_usb.write(bytes(b'ATE0\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        break

    serial_usb.flush()
    serial_usb.readline()
    
    IMEI = wwan.get_qmi_wwan_IMEI(serial_usb)
    print("QMI WWAN IMEI:", IMEI)
    
    CIMI = wwan.get_qmi_wwan_CIMI(serial_usb)
    print("QMI WWAN CIMI:", CIMI)
   
    cellular = wwan.get_qmi_wwan_cellular(serial_usb)
    print("QMI WWAN cellular:", cellular)

    phone_number = wwan.get_qmi_wwan_phone_number(serial_usb)
    print("QMI WWAN phone number:", phone_number)

    config = configparser.ConfigParser()
    config.read('/home/avilon/fmc_rpi_scripts/config.ini')

    config['fmu_info']['IMEI'] = str(IMEI)
    config['fmu_info']['CIMI'] = str(CIMI)
    if phone_number == None:
        config['fmu_info']['cellular'] = cellular
    else:
        config['fmu_info']['cellular'] =  ' - '.join([phone_number, cellular])
    with open('/home/avilon/fmc_rpi_scripts/config.ini', 'w') as configfile:
        config.write(configfile)

    component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER
    servingcell = 0
    rssi = 2
    err_bit_rate = 99
    temp = 25

    # create internet status mqtt service
    usrname = 'avicon'+config['fc_info']['displayserial36']
    pw = config['fc_info']['coreserial36']
    mq_client = mqtt.Client(usrname+"_internet_statys")
    mq_client.username_pw_set(username=usrname,password=pw)
    mq_client.tls_set(config['server']['certificates'])
    mq_client.tls_insecure_set(True)
    try:
        server = config['server']['dronenet']
        port = config['server'].getint('dronenet-port')
        print(server,port)
        mq_client.connect(server, port) #connect to broker
    except:
        time.sleep(10)
        print('connection failed')
    mq_client.loop_start()


    # start 4g signal
    while True: 
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split(":")

        if len(at_command_info) == 2: # csq len
            print(at_command_info[0], at_command_info[1])

            temp = base.measure_temp()

            mq_client.publish(topic="Security/"+usrname+"/mqtt_server/avilink/fmu_resp/internet_status", payload=at_command.encode('utf-8'), qos=0, retain=False)

            if at_command_info[0] == '+CSQ':
                csq_value = at_command_info[1].split(",")
                rssi = int(csq_value[0])
                err_bit_rate = int(csq_value[1])

                # fmu status go to user directly
                send_buff, length = avi.pack_computer_module_status_pkt(component_id,
                                            config['fmu_info']['version'],
                                            "avicon avilon 5G dev", # need to change
                                            config['fmu_info']['IMEI'],
                                            config['fmu_info']['cellular'],
                                            temp,
                                            config['fc_info']['firmwarever'],
                                            config['fc_info']['bootver'],
                                            config['fc_info']['coreserial36'],
                                            config['fc_info']['displayserial36'])
                mq_client.publish(topic="Security/"+usrname+"/mqtt_server/avilink/fmu_resp/computer_status", payload=send_buff, qos=0, retain=False)
                if config['fmu_info']['unix'] == 'unix_udp':
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)

                # internet pkt need to go to fcu
                send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                                servingcell,  # colume be ip in ethernet or wifi mode, SA/NSA Mode in LTE
                                                                1,            # 1 = wwan, 3 = rndis
                                                                rssi,         # lte rssi
                                                                err_bit_rate, # 
                                                                temp)         # fmu temperature
                ser.write(send_buff)

            elif at_command_info[0] == '+QENG':
                result = at_command_info[1].split(",")
                # print(len(result),"dsdsadsadsadsadsas")
                if len(result) == 2:
                    # servingcell
                    # print('wwan servingcell')
                    servingcell = 0
                elif len(result) == 18:
                    # 4G LTE SA mode
                    # print('4G LTE SA mode')
                    servingcell = 1
                elif len(result) == 11:
                    # NR5G-NSA EN-DC mode
                    # print('NR5G-NSA EN-DC mode')
                    servingcell = 2

            elif at_command_info[0] == '+CPIN':
                continue

            elif at_command_info[0] == '+CME ERROR':
                print('CME ERROR ERR code:',at_command_info[1])
                # if at_command_info[1] == str(13):
                #     print('(U)SIM failure')
                # serial_usb.write(bytes(b'AT+QPOWD\r'))
        
        rx_buffer = bytearray()

def serial_RDNIS_send_at():
    # os.system('sudo systemctl stop dhcpcd.service')
    ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]

    tic =  base.get_utc_time()
    toc =  base.get_utc_time()
    rdnis_err = 0;
    while True:
        # internet_lost_handle 
        try:
            time.sleep(1)
            serial_usb.write(bytes(b'AT+CSQ\r'))
            time.sleep(1)
            serial_usb.write(bytes(b'AT+CPIN?\r'))
            # time.sleep(1)
            # serial_usb.write(bytes(b'AT+QENG="servingcell?"\r'))
            
            # closing led while data idle @tx rx

            try:
                ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]
                if base.convertIpToInt(ip) != base.convertIpToInt("192.168.1.100"):
                    print("RNDIS Lost")
                    rdnis_err = rdnis_err+1
                    if rdnis_err > 5:
                        serial_usb.write(bytes(b'AT+CPWROFF\r'))
                    if config['internet'].getboolean('reconnect'):
                        print("ERROR")
                else:
                    rdnis_err = 0
            except OSError:
                print("RNDIS Lost")
                serial_usb.write(bytes(b'AT+CPWROFF\r'))
                if config['internet'].getboolean('reconnect'):
                    print("ERROR")

        except SerialException:
            if config['internet'].getboolean('reconnect'):
                print("ERROR")
        
def serial_RDNIS_receive():
    ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]

    rx_buffer = bytearray()

    # set echo mode
    serial_usb.flush()
    serial_usb.write(bytes(b'ATE0\r'))
    print("send ATE0")
    while True:
        time.sleep(0.5)
        rx_buffer = serial_usb.readline()
        serial_usb.write(bytes(b'ATE0\r'))
        print(len(rx_buffer))
        if len(rx_buffer) == 0:
            print('read empty')
            break
        else:
            at_command = str(rx_buffer, encoding = "utf-8")
            break

    time.sleep(0.5)
    serial_usb.flush()
    serial_usb.readline()
    
    # request IMEI
    try_times = 0
    serial_usb.write(bytes(b'AT+CGSN\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        print(try_times,at_command)

        at_command_info = at_command.split( )
        if try_times > IMEI_TRY_TIME:
            print("ME ERROR")
            serial_usb.write(bytes(b'AT+CPWROFF\r'))
            if config['internet'].getboolean('reconnect'):
                print("ERROR")

        if len(at_command_info) == 1:
            if at_command_info[0] != 'OK':
                try:
                    IMEI = int(at_command_info[0])
                    print("IMEI:",IMEI)
                    break;
                except ValueError:
                   pass
            else:
                serial_usb.flush()
                try_times = try_times+1
        else:
            serial_usb.flush()
            try_times = try_times+1
        pass

    try_times = 0
    serial_usb.flush()
    
    # request CIMI
    serial_usb.write(bytes(b'AT+CIMI\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")

        print(try_times,at_command)
        at_command_info = at_command.split( )
        if try_times > CIMI_TRY_TIME:
            print("SIM ERROR")
            serial_usb.write(bytes(b'AT+CPWROFF\r'))
            if config['internet'].getboolean('reconnect'):
                print("ERROR")

        if len(at_command_info) == 1:
            if at_command_info[0] != 'OK':
                try:
                    CIMI = int(at_command_info[0])
                    print("CIMI:",CIMI)
                    break;
                except ValueError:
                   pass
            else:
                serial_usb.flush()
                try_times = try_times+1
        else:
            serial_usb.flush()
            try_times = try_times+1
        pass

    # request Cellular
    try_times = 0
    serial_usb.write(bytes(b'AT+COPS?\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split(',')
        # print("Cellular Infomation: ",at_command, len(at_command_info))

        if len(at_command_info) == 4:
            cellular = at_command_info[2].replace('"', '')
            print("Cellular Infomation: ", cellular)
            break;
            # if at_command_info[0] != 'OK':
            #     try:
            #         IMEI = int(at_command_info[0])
            #         print("IMEI:",IMEI)
            #         break;
            #     except ValueError:
            #        pass
            # else:
            #     serial_usb.flush()
            #     try_times = try_times+1
        else:
            serial_usb.flush()
            try_times = try_times+1
        pass

    try_times = 0
    serial_usb.flush()

    try_times = 0
    serial_usb.write(bytes(b'AT+CNUM\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split(',')
        print("Phone Number: ",at_command, len(at_command_info))
        if len(at_command_info) == 3:
            phone_number = at_command_info[1].replace('"', '')
            print("Phone Number: ", phone_number)
            break;
            # if at_command_info[0] != 'OK':
            #     try:
            #         IMEI = int(at_command_info[0])
            #         print("IMEI:",IMEI)
            #         break;
            #     except ValueError:
            #        pass
            # else:
            #     serial_usb.flush()
            #     try_times = try_times+1
        elif len(at_command_info) == 1:
            phone_number = " "
            serial_usb.flush()
            try_times = try_times+1
            if try_times > 5:
               break;
        pass

    try_times = 0
    serial_usb.flush()

    f=open('/home/avilon/fmc_rpi_scripts/configuration/configuration')
    lines=f.readlines()
    fmu_rounting_device = lines[0].split('\n')
    core_id_36 = lines[28].split('\n')
    display_id_36 = lines[30].split('\n')
    firmware_ver_str = lines[31].split('\n')
    boot_ver_str = lines[32].split('\n')

    a_cellular = [phone_number, cellular]
    _cellular = ' - '.join(a_cellular)

    config = configparser.ConfigParser()
    config.read('/home/avilon/fmc_rpi_scripts/config.ini')
    config['fmu_info']['IMEI'] = str(IMEI)
    config['fmu_info']['CIMI'] = str(CIMI)
    config['fmu_info']['cellular'] = _cellular
    with open('/home/avilon/fmc_rpi_scripts/config.ini', 'w') as configfile:
        config.write(configfile)

    if fmu_rounting_device[0][0:16] == "landing_platform":
        component_id = avilink.AVILINK_COMPONENT_ID_Landing_Platform
    else:
        component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER

    # start 4g signal
    print("RDNIS Start running",ip)
    while True: 
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split( )
        print(at_command)
        temp = 25

        if len(at_command_info) == 2: # csq len
            if at_command_info[0] == '+CSQ:':


                csq_value = at_command_info[1].split(",")
                # print('4G port1: ' + at_command_info[0],csq_value[0],csq_value[1])

                rssi = int(csq_value[0])
                err_bit_rate = int(csq_value[1])
                if rssi < 2:
                    print('restart RNDIS')
                
                send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                                base.convertIpToInt(ip),
                                                                3,
                                                                rssi,
                                                                err_bit_rate,
                                                                temp)
                # route internet status to flight control
                ser.write(send_buff)
                
                a_cellular = [phone_number, cellular]
                _cellular = ' - '.join(a_cellular)
                # print(_cellular)
                send_buff, length = avi.pack_computer_module_status_pkt(component_id,
                                            config['fmu_info']['version'],
                                            config['fc_info']['displayserial36'], # need to change
                                            config['fmu_info']['IMEI'],
                                            config['fmu_info']['cellular'],
                                            temp,
                                            config['fc_info']['firmwarever'],
                                            config['fc_info']['bootver'],
                                            config['fc_info']['coreserial36'],
                                            config['fc_info']['displayserial36'])
                # route internet status to flight control

                if config['fmu_info']['unix'] == 'unix_udp':
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)
           
        elif len(at_command_info) == 1: # CM ERROR MSG 
            if at_command_info[0] == 'ERROR':
                print('sim card error')
                serial_usb.write(bytes(b'AT+CPWROFF\r'))
                if config['internet'].getboolean('reconnect'):
                    print("ERROR")
        
        rx_buffer = bytearray()

# try:
#     ip = os.popen('ip addr show eth0').read().split("inet")[1].split("/")[0]
#     print("Using Ethernet:", ip)
# except Exception as e:
#     print("not ethernet")

if config['internet']['type'] == 'wwan':
    print("checking 4G AT Command Port")
    rx_buffer = bytearray()
    # ckeck 4g uart port
    for i in range(4,5):
        try:
            
            check_usb_name = '/dev/QUECTEL_AT'
            print("trying to open 4G ", check_usb_name)
            if os.path.exists(check_usb_name):
                serial_usb = serial.Serial(
                    port=check_usb_name,
                    baudrate=115200,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    bytesize=serial.EIGHTBITS,
                    write_timeout = 1,
                    timeout=1)
                serial_usb.flush();
                serial_usb.write(bytes(b'AT+CSQ\r'))
            
                rx_buffer = serial_usb.read()
                if len(rx_buffer) > 0 and rx_buffer[0] != 0x00:
                    print('4G USB Port: ',len(rx_buffer),binascii.hexlify(rx_buffer), check_usb_name)
                    break
                else:
                    continue

                if i==5:
                    if config['internet'].getboolean('reconnect'):
                        print("ERROR")

            continue
        except (OSError, serial.SerialException):
            pass
        except multiprocessing.TimeoutError:
            pass

if config['internet']['type'] == 'rndis':

    # time.sleep(5)
    try:
        ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]
        print("Using RDNIS:", ip)
    except Exception as e:
        print("not RDNIS")

    rx_buffer = bytearray()
    for i in range(0,5):
        try:
            check_usb_name = '/dev/ttyACM'+str(i)
            print("Checking RDNIS Port RDNIS")
            if os.path.exists(check_usb_name):
                serial_usb = serial.Serial(
                    port=check_usb_name,
                    baudrate=115200,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    bytesize=serial.EIGHTBITS,
                    write_timeout = 1,
                    timeout=1)
                serial_usb.flush()
                serial_usb.write(bytes(b'AT+CSQ\r'))
            
                rx_buffer = serial_usb.read()
                if len(rx_buffer) > 0 and rx_buffer[0] != 0x00:
                    print('RDNIS Port: ',len(rx_buffer),binascii.hexlify(rx_buffer), check_usb_name)
                    serial_usb.flush()
                    # return
                else:
                    print('RDNIS Port: buffer error')

            # continue
        except (OSError, serial.SerialException):
            pass
        # except multiprocessing.TimeoutError:
        #     pass

if __name__ == '__main__':

    p1 = Process(target=listening_from_clients).start()
    p2 = Process(target=server_send_to_client).start()
    # p3 = Process(target=serial_ethernet_sending).start()
    # p3 = Process(target=serial_wifi_sending).start()

    if config['internet']['type'] == 'wifi': # using WIFI
        print('Using wifi module')
        p3 = Process(target=serial_wifi_sending).start()
    elif config['internet']['type'] == 'wwan': # using qmi wwan
        print('Using 4g_module ')
        p3 = Process(target=serial_4g_receive).start()
        time.sleep(5)
        p4 = Process(target=serial_4g_send_at).start()
    elif config['internet']['type'] == 'ethernet': # using ethernet
        print("Using Ethernet",ip)
        p3 = Process(target=serial_ethernet_sending).start()
    elif config['internet']['type'] == 'rndis': # using rndis
        print("Using RDNIS:", ip)
        p3 = Process(target=serial_RDNIS_receive).start()
        time.sleep(5)
        p4 = Process(target=serial_RDNIS_send_at).start()
