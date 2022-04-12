import os
import socket
import sys
import binascii
import time
import serial
import configuration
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

config = configparser.ConfigParser()
config.read('config.ini')
config['server']['dronenet']

IMEI_TRY_TIME = 10
CIMI_TRY_TIME = 10

conf = configuration.avicon_computer()
avi = avilink.Monitor() 
packet = avilink.AviLinkPacket()


#Get CPU temperature using 'vcgencmd measure_temp'                                      
def measure_temp():
    temp = os.popen('vcgencmd measure_temp').readline()
    return(temp.replace("temp=","").replace("'C\n",""))

# start internal commmunication service
if config['fmu_info']['unix']:
    # Create serial port rx
    server_address = './configuration/serial_server'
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
    client1_address = './configuration/mqtt_avicon_server'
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
        ser = serial.Serial(port = '/dev/ttyUSB0', baudrate = 460800, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)
        break;
    except serial.SerialException:
        print("retrying...")

def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # doesn't even have to be reachable
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def replace_line(file_name, line_num, text):
    lines = open(file_name, 'r').readlines()
    lines[line_num] = text
    out = open(file_name, 'w+')
    out.writelines(lines)
    out.close()

def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

def convertIpToInt(ip):
    return sum([int(ipField) << 8*index for index, ipField in enumerate(reversed(ip.split('.')))])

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

        except serial.SerialException:
            print("serial error")

        if config['fmu_info']['unix'] == 'unix_udp':
            client1.sendall(rx_buffer)
            # print(binascii.hexlify(rx_buffer))
        else:
            client1.sendto(rx_buffer, client1_address)
            # print(binascii.hexlify(rx_buffer))
        rx_buffer = bytearray()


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
        toc = get_utc_time()
        if (toc - tic) > 10000: 
            print('ethernet send out')
            tic = get_utc_time()
            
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
    # f=open('/dev/shm/configuration/configuration')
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

    while True:
        time.sleep(1)
        conf.enable_4g=0
        send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                convertIpToInt(ip),
                                                conf.enable_4g,
                                                25,
                                                0,
                                                35)
                    # route internet status to flight control
        ser.write(send_buff)

def serial_4g_send_at():
    # os.system('sudo systemctl stop dhcpcd.service')

    tic = 0
    toc = 0
    while True:
        try:
            time.sleep(1)
            serial_usb.write(bytes(b'AT+CSQ\r'))
            time.sleep(1)
            serial_usb.write(bytes(b'AT+CPIN?\r'))
            time.sleep(1)
            serial_usb.write(bytes(b'AT+qnwinfo\r'))
        except SerialException:
            print('serial error')

def serial_4g_receive():

    rx_buffer = bytearray()

    # set echo mode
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

    f=open('./configuration/configuration')
    lines=f.readlines()
    fmu_rounting_device = lines[0].split('\n')
    core_id_36 = lines[28].split('\n')
    display_id_36 = lines[30].split('\n')
    firmware_ver_str = lines[31].split('\n')
    boot_ver_str = lines[32].split('\n')

    a_cellular = [phone_number, cellular]
    _cellular = ' - '.join(a_cellular)

    config['fmu_info']['IMEI'] = str(IMEI)
    config['fmu_info']['CIMI'] = str(CIMI)
    config['fmu_info']['cellular'] = _cellular
    with open('config.ini', 'w') as configfile:
        config.write(configfile)

    component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER
    # start 4g signal
    while True: 
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split( )
        print(at_command)
        temp = 20

        if len(at_command_info) == 2: # csq len
            if at_command_info[0] == '+CSQ:':
                csq_value = at_command_info[1].split(",")
                rssi = int(csq_value[0])
                err_bit_rate = int(csq_value[1])

                send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                                0,
                                                                1,
                                                                rssi,
                                                                err_bit_rate,
                                                                temp)
                ser.write(send_buff)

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
           
        elif len(at_command_info) == 3: # CM ERROR MSG 
            if at_command_info[0] == '+CME' and at_command_info[1] == 'ERROR:':
                print('sim card error')
                # serial_usb.write(bytes(b'AT+QPOWD\r'))
        
        rx_buffer = bytearray()

def serial_RDNIS_send_at():
    # os.system('sudo systemctl stop dhcpcd.service')
    ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]

    tic = get_utc_time()
    toc = get_utc_time()
    rdnis_err = 0;
    while True:
        # internet_lost_handle 
        try:
            time.sleep(1)
            serial_usb.write(bytes(b'AT+CSQ\r'))
            time.sleep(1)
            serial_usb.write(bytes(b'AT+CPIN?\r'))
            # closing led while data idle @tx rx

            try:
                ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]
                if convertIpToInt(ip) != convertIpToInt("192.168.1.100"):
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

    f=open('./configuration/configuration')
    lines=f.readlines()
    fmu_rounting_device = lines[0].split('\n')
    core_id_36 = lines[28].split('\n')
    display_id_36 = lines[30].split('\n')
    firmware_ver_str = lines[31].split('\n')
    boot_ver_str = lines[32].split('\n')

    a_cellular = [phone_number, cellular]
    _cellular = ' - '.join(a_cellular)

    config['fmu_info']['IMEI'] = str(IMEI)
    config['fmu_info']['CIMI'] = str(CIMI)
    config['fmu_info']['cellular'] = _cellular
    with open('config.ini', 'w') as configfile:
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
                                                                convertIpToInt(ip),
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
    for i in range(2,5):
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
    # for i in range(0,5):
    try:
        check_usb_name = '/dev/ttyACM1'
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
            serial_usb.flush();
            serial_usb.write(bytes(b'AT+CSQ\r'))
        
            rx_buffer = serial_usb.read()
            if len(rx_buffer) > 0 and rx_buffer[0] != 0x00:
                print('RDNIS Port: ',len(rx_buffer),binascii.hexlify(rx_buffer), check_usb_name)
                serial_usb.flush()
                # return
            else:
                print('RDNIS Port: buffer error')
            #     continue

            # if i==5:
            #     if config['internet'].getboolean('reconnect'):
            #         print("ERROR")

        # continue
    except (OSError, serial.SerialException):
        pass
    except multiprocessing.TimeoutError:
        pass

if __name__ == '__main__':

    p1 = Process(target=listening_from_clients).start()
    p2 = Process(target=server_send_to_client).start()
    # p3 = Process(target=serial_ethernet_sending).start()
    # p3 = Process(target=serial_wifi_sending).start()

    if config['internet']['type'] == 'wifi': # using WIFI
        print('Using wifi module')
        p3 = Process(target=serial_wifi_sending).start()
    elif config['internet']['type'] == 'wwan': # using EC25
        print('Using 4g_module ')
        p3 = Process(target=serial_4g_receive).start()
        time.sleep(5)
        p4 = Process(target=serial_4g_send_at).start()
    elif config['internet']['type'] == 'ethernet': # using ethernet
        print("Using Ethernet",ip)
        p3 = Process(target=serial_ethernet_sending).start()
    elif config['internet']['type'] == 'rndis': # using ubloxAG/RDNIS
        print("Using RDNIS:", ip)
        p3 = Process(target=serial_RDNIS_receive).start()
        time.sleep(5)
        p4 = Process(target=serial_RDNIS_send_at).start()
