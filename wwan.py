"""DEPRECATED (2026-07-30) -- superseded by fmu-core's modem handling. Not deployed.

Nothing invokes this: no systemd unit, no shell script. `4g_online.service` runs
`shell/dial.sh`, which is pure shell. The only importer is `serial_port_server.py`,
itself deprecated.

fmu-core probes the modem for IMEI/CIMI/cellular and the phone number at
`main.go:517-561` and persists them via the packet-28 `SaveOptions` path, so the
config.ini writes here (:203-209) are redundant as well as unreachable.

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
import configparser
import io
import subprocess
import ast
import json

IMEI_TRY_TIME = 10
CIMI_TRY_TIME = 10

def wwan_init():
    print("checking 4G AT Command Port")
    rx_buffer = bytearray()
    # ckeck 4g uart port
    for i in range(3,5):
        try:
            check_usb_name = '/dev/ttyUSB'+str(i)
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
                    return serial_usb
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

def serial_4g_send_at(serial_usb):
    while True:
        try:
            time.sleep(3)
            serial_usb.write(bytes(b'AT+CSQ\r'))
            time.sleep(3)
            serial_usb.write(bytes(b'AT+CPIN?\r'))
            time.sleep(3)
            serial_usb.write(bytes(b'AT+QENG="servingcell"\r'))
        except SerialException:
            print('serial error')

def serial_4g_receive(serial_usb,ser):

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
    
    # request IMEI
    try_times = 0
    serial_usb.flush()
    serial_usb.write(bytes(b'AT+CGSN\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        print(try_times,at_command)

        at_command_info = at_command.split( )
        if try_times > IMEI_TRY_TIME:
            print("ME ERROR")
            serial_usb.write(bytes(b'AT+QPOWD\r'))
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
            serial_usb.write(bytes(b'AT+QPOWD\r'))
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

    try_times = 0
    serial_usb.flush()
    serial_usb.write(bytes(b'AT+COPS?\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split(',')

        if len(at_command_info) == 4:
            cellular = at_command_info[2].replace('"', '')
            print("Cellular Infomation: ", cellular)
            break;
        else:
            serial_usb.flush()
            try_times = try_times+1
        pass

    try_times = 0
    serial_usb.flush()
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
        elif len(at_command_info) == 1:
            phone_number = " "
            serial_usb.flush()
            try_times = try_times+1
            if try_times > 5:
               break;
        pass

    try_times = 0
    serial_usb.flush()

    config = configparser.ConfigParser()
    config.read('/home/avilon/fmc_rpi_scripts/config.ini')

    config['fmu_info']['IMEI'] = str(IMEI)
    config['fmu_info']['CIMI'] = str(CIMI)
    config['fmu_info']['cellular'] =  ' - '.join([phone_number, cellular])
    with open('/home/avilon/fmc_rpi_scripts/config.ini', 'w') as configfile:
        config.write(configfile)

    component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER
    servingcell = 0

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
        temp = 20

        if len(at_command_info) == 2: # csq len
            print(at_command_info[0], at_command_info[1])

            temp = base.measure_temp()

            mq_client.publish(topic="Security/"+usrname+"/mqtt_server/avilink/data/telemetry/fmu_resp/internet_status", payload=at_command.encode('utf-8'), qos=0, retain=False)
            if at_command_info[0] == '+CSQ':
                csq_value = at_command_info[1].split(",")
                rssi = int(csq_value[0])
                err_bit_rate = int(csq_value[1])
               
                # # internet pkt need to go to fcu
                # send_buff, length = avi.pack_internet_info_pkt(component_id,
                #                                                 servingcell,  # colume be ip in ethernet or wifi mode, SA/NSA Mode in LTE
                #                                                 1,            # 1 = wwan, 3 = rndis
                #                                                 rssi,         # lte rssi
                #                                                 err_bit_rate, # 
                #                                                 temp)         # fmu temperature
                # ser.write(send_buff)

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
                if config['fmu_info']['unix'] == 'unix_udp':
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)

            elif at_command_info[0] == '+QENG':
                result = at_command_info[1].split(",")
                if len(result) == 2:
                    # servingcell
                    # print('wwan servingcell')
                    servingcell = 0
                elif len(result) == 18:
                    # 4G LTE SA mode
                    # print('4G LTE SA mode')
                    servingcell = 1
                elif len(result) == 7:
                    # NR5G-NSA EN-DC mode
                    # print('NR5G-NSA EN-DC mode')
                    servingcell = 2

            elif at_command_info[0] == '+CME ERROR':
                print('CME ERROR ERR code:',at_command_info[1])
                # if at_command_info[1] == str(13):
                #     print('(U)SIM failure')
                # serial_usb.write(bytes(b'AT+QPOWD\r'))
        
        rx_buffer = bytearray()

def get_qmi_wwan_IMEI(serial_usb):
    # request IMEI
    try_times = 0
    serial_usb.flush()
    serial_usb.write(bytes(b'AT+CGSN\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        # print(try_times,at_command)

        at_command_info = at_command.split( )
        if try_times > IMEI_TRY_TIME:
            print("ME ERROR")
            serial_usb.write(bytes(b'AT+QPOWD\r'))
            if config['internet'].getboolean('reconnect'):
                print("ERROR")

        if len(at_command_info) == 1:
            if at_command_info[0] != 'OK':
                try:
                    IMEI = int(at_command_info[0])
                    # print("IMEI:",IMEI)
                    serial_usb.flush()
                    return IMEI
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
        

def get_qmi_wwan_CIMI(serial_usb):
    # request CIMI
    try_times = 0
    serial_usb.write(bytes(b'AT+CIMI\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")

        # print(try_times,at_command)
        at_command_info = at_command.split( )
        if try_times > CIMI_TRY_TIME:
            print("SIM ERROR")
            serial_usb.write(bytes(b'AT+QPOWD\r'))
            if config['internet'].getboolean('reconnect'):
                print("ERROR")

        if len(at_command_info) == 1:
            if at_command_info[0] != 'OK':
                try:
                    CIMI = int(at_command_info[0])
                    # print("CIMI:",CIMI)
                    serial_usb.flush()
                    return CIMI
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


def get_qmi_wwan_cellular(serial_usb):
    try_times = 0
    serial_usb.write(bytes(b'AT+COPS?\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split(',')

        if len(at_command_info) == 4:
            cellular = at_command_info[2].replace('"', '')
            # print("Cellular Infomation: ", cellular)
            serial_usb.flush()
            return cellular
            break;
        else:
            serial_usb.flush()
            try_times = try_times+1
        pass

def get_qmi_wwan_phone_number(serial_usb):
    # read out the setting phone number
    serial_usb.write(bytes(b'AT+CPBR=1\r'))
    while True:
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split(":")
        print(at_command)

        if len(at_command_info) == 2:
            if at_command_info[0] == '+CPBR':
                modem_info = at_command_info[1].split(',')
                # print("Phone Number is:",modem_info[1])
                serial_usb.flush()
                return modem_info[1]
                break;
            if at_command_info[0] == '+CME ERROR':
                serial_usb.flush()
                return "Number Not Set"
        pass