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
import RPi.GPIO as GPIO
import atexit
import os 
from numpy import base_repr

IMEI_TRY_TIME = 10
CIMI_TRY_TIME = 10

conf = configuration.avicon_computer()
avi = avilink.Monitor() 
packet = avilink.AviLinkPacket()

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


#Get CPU temperature using 'vcgencmd measure_temp'                                      
def measure_temp():
    temp = os.popen('vcgencmd measure_temp').readline()
    return(temp.replace("temp=","").replace("'C\n",""))

# start internal commmunication service
if conf.is_unix_udp:
    # Create serial port rx
    server_address = '/dev/shm/configuration/serial_server'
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
    client1_address = '/dev/shm/configuration/mqtt_avicon_server'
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

# print("start running!")
# with serial.Serial('/dev/ttyS0', 460800) as ser:
#     param_id = 0
#     param_type = 4
#     ack = 0
#     _payload,length = avi.pack_cmd_request_fc_ver_and_id(avilink.AVILINK_COMPONENT_ID_APP, 1 )
#     print(_payload)
#     ser.write(_payload)
#     start_time = 0

#     got_resp = False
#     param_counts = 0
#     while not got_resp:

#         if (time.time() - start_time ) >0.05:
#             start_time = time.time()
#             ser.write(_payload)
#             print("resending...")

#         bs = ser.read(ser.in_waiting)
#         for b in bs:
#             if avi.decode(packet, b) == True:
#                 # print("got it",packet)
#                 if packet.op == avilink.AVILINK_OPERATION_RESPONSE:
                    
#                     if packet.id == avilink.AVILINK_CMD_REQUEST_FC_VER_AND_ID:
#                         print("got it")
#                         firmware_ver = []
#                         core_id = []
#                         display_id = []
#                         ack,firmware_ver,boot_ver,core_id,display_id= avi.decode_resp_request_fc_ver_and_id(packet) 
#                         print("ack:", ack)
#                         print("firmware_ver:",firmware_ver )
#                         print("boot ver:",boot_ver)
#                         print("core_id:", binascii.hexlify(core_id) )
#                         print("display_id:",binascii.hexlify(display_id) )

#                         firmware_ver_str  = firmware_ver.decode('utf-8')
#                         boot_ver_str  = boot_ver.decode('utf-8')

#                         print("firmware_ver:",firmware_ver_str )
#                         print("boot ver:",boot_ver_str)
                        
#                         display_id_int  = int.from_bytes( display_id, byteorder='little', signed=False )
#                         core_id_int  = int.from_bytes( core_id, byteorder='little', signed=False )
#                         print("order is LSB")
#                         print("core id(hex):", hex(core_id_int),"len:",len(core_id))
#                         print("core id(base10):", core_id_int)
#                         print("core id(base36):", base36encode(core_id_int))
#                         print("core id(base36 numpy)", base_repr(core_id_int, 36))
#                         print("display id(hex):", hex(display_id_int),"len:",len(display_id))
#                         print("display id(base10):", display_id_int)
#                         print("display id(base36):", base36encode(display_id_int))
#                         print("display id(numpy base36):", base_repr(display_id_int, 36))
#                         got_resp = True

while True:
    try:
        print("trying to open serial port..")
        ser = serial.Serial(port = '/dev/ttyS0', baudrate = 460800, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)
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

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_TX_ledState = False
    GPIO_PIN_U1_TX = 2
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO.output(GPIO_PIN_U1_TX, GPIO_PIN_U1_TX_ledState)
    GPIO_PIN_U1_TX = 23
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO.output(GPIO_PIN_U1_TX, GPIO_PIN_U1_TX_ledState)

    while True:
        # receive from cam and mqtt_avicon
        message, address = sock.recvfrom(5200)
        # print("ip:",address,"data:", binascii.hexlify(message))
        try:
            ser.write(message)
            GPIO_PIN_U1_TX_ledState = not GPIO_PIN_U1_TX_ledState
            GPIO_PIN_U1_TX = 2
            GPIO.output(GPIO_PIN_U1_TX, GPIO_PIN_U1_TX_ledState)
            GPIO_PIN_U1_TX = 23
            GPIO.output(GPIO_PIN_U1_TX, GPIO_PIN_U1_TX_ledState)
        except serial.SerialException:
            os.system('sudo systemctl restart mqtt_avicon.service')
            os.system('sudo systemctl stop serial_port.service')

def server_send_to_client():

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_RX_ledState = False
    GPIO_PIN_U1_RX = 3
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)
    GPIO.output(GPIO_PIN_U1_RX, GPIO_PIN_U1_RX_ledState)
    GPIO_PIN_U1_RX = 27
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)
    GPIO.output(GPIO_PIN_U1_RX, GPIO_PIN_U1_RX_ledState)
  
    rx_buffer = bytearray()
    while True: 
        # receive from fcu serial port to mqtt_avicon
        try:
            rx_byte = int.from_bytes(ser.read(), byteorder='little', signed=False)
            GPIO_PIN_U1_RX_ledState = not GPIO_PIN_U1_RX_ledState
            GPIO_PIN_U1_RX = 3
            GPIO.output(GPIO_PIN_U1_RX, GPIO_PIN_U1_RX_ledState)
            GPIO_PIN_U1_RX = 27
            GPIO.output(GPIO_PIN_U1_RX, GPIO_PIN_U1_RX_ledState)

        except serial.SerialException:
            os.system('sudo systemctl restart mqtt_avicon.service')
            os.system('sudo systemctl stop serial_port.service')
        rx_buffer.append(rx_byte);

        if conf.is_unix_udp:
            client1.sendall(rx_buffer)
        else:
            client1.sendto(rx_buffer, client1_address)
        # print(binascii.hexlify(rx_buffer))
        rx_buffer = bytearray()


def serial_ethernet_sending():
    # stop 4g service
    os.system('sudo systemctl stop 4g_online.service')

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_TX = 2
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO_PIN_U1_TX = 23
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO_PIN_U1_RX = 3
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)
    GPIO_PIN_U1_RX = 27
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)

    tic = 0
    toc = 0
    f=open('/dev/shm/configuration/configuration')
    lines=f.readlines()
    fmu_rounting_device = lines[0].split('\n')
    core_id_36 = lines[28].split('\n')
    display_id_36 = lines[30].split('\n')
    firmware_ver_str = lines[31].split('\n')
    boot_ver_str = lines[32].split('\n')

    if fmu_rounting_device[0][0:16] == "landing_platform":
        component_id = avilink.AVILINK_COMPONENT_ID_Landing_Platform
    else:
        component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER

    while True:
        # internet_lost_handle
        toc = get_utc_time()
        if (toc - tic) > 10000: 
            print(lines[28].split('\n'),lines[30].split('\n'))

            # closing led while data idle @tx rx
            GPIO_PIN_U1_TX = 2
            GPIO.output(GPIO_PIN_U1_TX, False)
            GPIO_PIN_U1_TX = 23
            GPIO.output(GPIO_PIN_U1_TX, False)
            GPIO_PIN_U1_TX = 3
            GPIO.output(GPIO_PIN_U1_RX, False)
            GPIO_PIN_U1_TX = 27
            GPIO.output(GPIO_PIN_U1_RX, False)
            try:
                ip = os.popen('ip addr show eth0').read().split("inet")[1].split("/")[0]
                print("Ethernet: ", ip)
                temp = int(float(measure_temp())*100)
                send_buff, length = avi.pack_internet_info_pkt(component_id,
                                            convertIpToInt(ip),
                                            conf.enable_4g,
                                            0,
                                            0,
                                            temp)
                # route internet status to flight control
                ser.write(send_buff)

                send_buff, length = avi.pack_computer_module_status_pkt(component_id,
                                            conf.version,
                                            conf.device_name,
                                            " ",
                                            " ",
                                            measure_temp(),
                                            firmware_ver_str[0],
                                            boot_ver_str[0],
                                            core_id_36[0],
                                            display_id_36[0])

                # # route internet status to flight control
                # # ser.write(send_buff)

                if conf.is_unix_udp:
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)
            except OSError:
                print ('Not in range or no ethernet signal.')
            
            tic = get_utc_time()
            
def serial_wifi_sending():
    # stop 4g service
    os.system('sudo systemctl stop 4g_online.service')

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_TX = 2
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO_PIN_U1_TX = 23
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO_PIN_U1_RX = 3
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)
    GPIO_PIN_U1_RX = 27
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)

    # check wireless interface address
    addrs = psutil.net_if_addrs()
    if_addrs = sorted(addrs.keys())

    wireless_interface ='N/A'
    for addr in if_addrs:
        if addr[0:2] == 'wl':
            wireless_interface = addr
            # enhace wifi power
            os.system('iwconfig '+wireless_interface+' txpower 30')
            print('wireless interface address: ',addr)
            break

    tic = 0
    toc = 0
    f=open('/dev/shm/configuration/configuration')
    lines=f.readlines()
    fmu_rounting_device = lines[0].split('\n')
    core_id_36 = lines[28].split('\n')
    display_id_36 = lines[30].split('\n')
    firmware_ver_str = lines[31].split('\n')
    boot_ver_str = lines[32].split('\n')

    if fmu_rounting_device[0][0:16] == "landing_platform":
        component_id = avilink.AVILINK_COMPONENT_ID_Landing_Platform
    else:
        component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER

    while True:
        # internet_lost_handle
        toc = get_utc_time()
        if (toc - tic) > 10000: 
            print(lines[28].split('\n'),lines[30].split('\n'))

            # closing led while data idle @tx rx
            GPIO_PIN_U1_TX = 2
            GPIO.output(GPIO_PIN_U1_TX, False)
            GPIO_PIN_U1_TX = 23
            GPIO.output(GPIO_PIN_U1_TX, False)
            GPIO_PIN_U1_TX = 3
            GPIO.output(GPIO_PIN_U1_RX, False)
            GPIO_PIN_U1_TX = 27
            GPIO.output(GPIO_PIN_U1_RX, False)
            try:
                #this code only for asus wifi dongle
                ip = os.popen('ip addr show '+wireless_interface).read().split("inet")[1].split("/")[0]
                cmd = "iwconfig "+wireless_interface+" | grep Signal | /usr/bin/awk '{print $4}' | /usr/bin/cut -d'=' -f2"
                strDbm = os.popen(cmd).read()
                if (strDbm):
                    try: 
                        dbm = int(os.popen(cmd).read())
                        quality = 2 * (dbm + 100)
                    except ValueError:
                        signal = strDbm.split('/')
                        dbm=int((int(signal[0])/2)-100)
                        quality = 2 * (dbm + 100)
                    temp = int(float(measure_temp())*100)
                    print (wireless_interface,ip,dbm,quality,temp)
                    send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                convertIpToInt(ip),
                                                conf.enable_4g,
                                                abs(dbm),
                                                0,
                                                temp)
                    # route internet status to flight control
                    ser.write(send_buff)

                    send_buff, length = avi.pack_computer_module_status_pkt(component_id,
                                                conf.version,
                                                conf.device_name,
                                                " ",
                                                " ",
                                                measure_temp(),
                                                firmware_ver_str[0],
                                                boot_ver_str[0],
                                                core_id_36[0],
                                                display_id_36[0])

                    # # route internet status to flight control
                    # # ser.write(send_buff)

                    if conf.is_unix_udp:
                        client1.sendall(send_buff)
                    else:
                        client1.sendto(send_buff, client1_address)
                        
                else:
                    print ('Not in range or no Wi-Fi signal.')
            except IndexError:
                os.system('sudo systemctl restart serial_port.service')
                print ('wlan0 lost event.')
            except OSError:
                os.system('sudo systemctl restart serial_port.service')
                print ('wlan0 os lost event.')
            
            tic = get_utc_time()


def serial_4g_send_at():
    # os.system('sudo systemctl stop dhcpcd.service')


    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_TX = 2
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO_PIN_U1_TX = 23
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)

    GPIO_PIN_U1_RX = 3
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)
    GPIO_PIN_U1_RX = 27
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)

    tic = 0
    toc = 0
    while True:
        # internet_lost_handle
        toc = get_utc_time()
        if (toc - tic) > 50000: 
            try:
                serial_usb.write(bytes(b'AT+CSQ\r'))
                serial_usb.write(bytes(b'AT+CPIN?\r'))

                # closing led while data idle @tx rx
                GPIO_PIN_U1_TX = 2
                GPIO.output(GPIO_PIN_U1_TX, False)
                GPIO_PIN_U1_TX = 23
                GPIO.output(GPIO_PIN_U1_TX, False)

                GPIO_PIN_U1_RX = 3
                GPIO.output(GPIO_PIN_U1_RX, False)
                GPIO_PIN_U1_RX = 27
                GPIO.output(GPIO_PIN_U1_RX, False)
                tic = get_utc_time()
            except SerialException:
                if conf.enable_4g_reconnect:
                    os.system('sudo reboot')
                else:
                    os.system('sudo systemctl restart mqtt_avicon.service')
                    os.system('sudo systemctl stop serial_port.service')
        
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
            if conf.enable_4g_reconnect:
                os.system('sudo reboot')
            else:
                os.system('sudo systemctl restart mqtt_avicon.service')
                os.system('sudo systemctl stop serial_port.service')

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
            if conf.enable_4g_reconnect:
                os.system('sudo reboot')
            else:
                os.system('sudo systemctl restart mqtt_avicon.service')
                os.system('sudo systemctl stop serial_port.service')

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

    f=open('/dev/shm/configuration/configuration')
    lines=f.readlines()
    fmu_rounting_device = lines[0].split('\n')
    core_id_36 = lines[28].split('\n')
    display_id_36 = lines[30].split('\n')
    firmware_ver_str = lines[31].split('\n')
    boot_ver_str = lines[32].split('\n')



    if fmu_rounting_device[0][0:16] == "landing_platform":
        component_id = avilink.AVILINK_COMPONENT_ID_Landing_Platform
    else:
        component_id = avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER

    # start 4g signal
    while True: 
        rx_buffer = serial_usb.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split( )
        print(at_command)
        temp = int(float(measure_temp())*100)

        if len(at_command_info) == 2: # csq len
            if at_command_info[0] == '+CSQ:':
                csq_value = at_command_info[1].split(",")
                # print('4G port1: ' + at_command_info[0],csq_value[0],csq_value[1])
                
                # ip = os.popen('ip addr show ppp0').read().split("inet ")[1].split("/")[0]
                # print("4G IP:", ip, int(csq_value[0]),int(csq_value[1]))
                rssi = int(csq_value[0])
                err_bit_rate = int(csq_value[1])
                if rssi < 2:
                    print('restart 4G')
                    os.system('sudo systemctl restart 4g_online.service')

                # print (wireless_interface,ip,dbm,quality,temp)
                send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                                0,
                                                                conf.enable_4g,
                                                                rssi,
                                                                err_bit_rate,
                                                                temp)
                # route internet status to flight control
                ser.write(send_buff)
                a_cellular = [phone_number, cellular]
                _cellular = ' - '.join(a_cellular)
                # print(_cellular)
                send_buff, length = avi.pack_computer_module_status_pkt(component_id,
                                            conf.version,
                                            conf.device_name,
                                            IMEI,
                                            _cellular,
                                            measure_temp(),
                                            firmware_ver_str[0],
                                            boot_ver_str[0],
                                            core_id_36[0],
                                            display_id_36[0])
                # route internet status to flight control

                if conf.is_unix_udp:
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)
           
        elif len(at_command_info) == 3: # CM ERROR MSG 
            if at_command_info[0] == '+CME' and at_command_info[1] == 'ERROR:':
                print('sim card error')
                serial_usb.write(bytes(b'AT+QPOWD\r'))
                if conf.enable_4g_reconnect:
                    os.system('sudo reboot')
                else:
                    os.system('sudo systemctl restart deploy.service')
        
        rx_buffer = bytearray()

def serial_RDNIS_send_at():
    # os.system('sudo systemctl stop dhcpcd.service')
    ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_TX = 2
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO_PIN_U1_TX = 23
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)

    GPIO_PIN_U1_RX = 3
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)
    GPIO_PIN_U1_RX = 27
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)

    tic = get_utc_time()
    toc = get_utc_time()
    rdnis_err = 0;
    while True:
        # internet_lost_handle
        toc = get_utc_time()
        if (toc - tic) > 50000: 
            try:
                serial_usb.write(bytes(b'AT+CSQ\r'))
                serial_usb.write(bytes(b'AT+CPIN?\r'))
                # closing led while data idle @tx rx
                GPIO_PIN_U1_TX = 2
                GPIO.output(GPIO_PIN_U1_TX, False)
                GPIO_PIN_U1_TX = 23
                GPIO.output(GPIO_PIN_U1_TX, False)

                GPIO_PIN_U1_RX = 3
                GPIO.output(GPIO_PIN_U1_RX, False)
                GPIO_PIN_U1_RX = 27
                GPIO.output(GPIO_PIN_U1_RX, False)
                tic = get_utc_time()

                try:
                    ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]
                    if convertIpToInt(ip) != convertIpToInt("192.168.1.100"):
                        print("RNDIS Lost")
                        rdnis_err = rdnis_err+1
                        if rdnis_err > 5:
                            serial_usb.write(bytes(b'AT+CPWROFF\r'))
                            if conf.enable_4g_reconnect:
                                os.system('sudo reboot')
                            else:
                                os.system('sudo systemctl restart mqtt_avicon.service')
                                os.system('sudo systemctl stop serial_port.service')
                    else:
                        rdnis_err = 0
                except OSError:
                    print("RNDIS Lost")
                    serial_usb.write(bytes(b'AT+CPWROFF\r'))
                    if conf.enable_4g_reconnect:
                        os.system('sudo reboot')
                    else:
                        os.system('sudo systemctl restart mqtt_avicon.service')
                        os.system('sudo systemctl stop serial_port.service')

            except SerialException:
                if conf.enable_4g_reconnect:
                    os.system('sudo reboot')
                else:
                    os.system('sudo systemctl restart mqtt_avicon.service')
                    os.system('sudo systemctl stop serial_port.service')
        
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
            if conf.enable_4g_reconnect:
                os.system('sudo reboot')
            else:
                os.system('sudo systemctl restart mqtt_avicon.service')
                os.system('sudo systemctl stop serial_port.service')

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
            if conf.enable_4g_reconnect:
                os.system('sudo reboot')
            else:
                os.system('sudo systemctl restart mqtt_avicon.service')
                os.system('sudo systemctl stop serial_port.service')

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

    f=open('/dev/shm/configuration/configuration')
    lines=f.readlines()
    fmu_rounting_device = lines[0].split('\n')
    core_id_36 = lines[28].split('\n')
    display_id_36 = lines[30].split('\n')
    firmware_ver_str = lines[31].split('\n')
    boot_ver_str = lines[32].split('\n')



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
        temp = int(float(measure_temp())*100)

        if len(at_command_info) == 2: # csq len
            if at_command_info[0] == '+CSQ:':


                csq_value = at_command_info[1].split(",")
                # print('4G port1: ' + at_command_info[0],csq_value[0],csq_value[1])

                rssi = int(csq_value[0])
                err_bit_rate = int(csq_value[1])
                if rssi < 2:
                    print('restart RNDIS')
                    os.system('sudo systemctl restart 4g_online.service')
                
                # print(rssi, err_bit_rate)
                # print (wireless_interface,ip,dbm,quality,temp)
                send_buff, length = avi.pack_internet_info_pkt(component_id,
                                                                convertIpToInt(ip),
                                                                conf.enable_4g,
                                                                rssi,
                                                                err_bit_rate,
                                                                temp)
                # route internet status to flight control
                ser.write(send_buff)
                
                a_cellular = [phone_number, cellular]
                _cellular = ' - '.join(a_cellular)
                # print(_cellular)
                send_buff, length = avi.pack_computer_module_status_pkt(component_id,
                                            conf.version,
                                            conf.device_name,
                                            IMEI,
                                            _cellular,
                                            measure_temp(),
                                            firmware_ver_str[0],
                                            boot_ver_str[0],
                                            core_id_36[0],
                                            display_id_36[0])
                # route internet status to flight control

                if conf.is_unix_udp:
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)
           
        elif len(at_command_info) == 1: # CM ERROR MSG 
            if at_command_info[0] == 'ERROR':
                print('sim card error')
                serial_usb.write(bytes(b'AT+CPWROFF\r'))
                if conf.enable_4g_reconnect:
                    os.system('sudo reboot')
                else:
                    os.system('sudo systemctl restart deploy.service')
        
        rx_buffer = bytearray()



def cleanup_function():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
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

atexit.register(cleanup_function)

try:
    ip = os.popen('ip addr show eth0').read().split("inet")[1].split("/")[0]
    print("Using Ethernet:", ip)
    conf.enable_4g = 2
except Exception as e:
    print("not ethernet")



if conf.enable_4g == 1:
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
                    if conf.enable_4g_reconnect:
                        os.system('sudo reboot')
                    else:
                        os.system('sudo systemctl restart mqtt_avicon.service')
                        os.system('sudo systemctl stop serial_port.service')

            continue
        except (OSError, serial.SerialException):
            pass
        except multiprocessing.TimeoutError:
            pass

if conf.enable_4g == 3:

    # time.sleep(5)
    try:
        ip = os.popen('ip addr show usb0').read().split("inet")[1].split("/")[0]
        print("Using RDNIS:", ip)
        conf.enable_4g = 3
    except Exception as e:
        print("not RDNIS")

    rx_buffer = bytearray()
    # for i in range(0,5):
    try:
        check_usb_name = '/dev/ttyACM0'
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
                os.system('sudo systemctl restart mqtt_avicon.service')
                os.system('sudo systemctl stop serial_port.service')
            #     continue

            # if i==5:
            #     if conf.enable_4g_reconnect:
            #         os.system('sudo reboot')
            #     else:
            #         os.system('sudo systemctl restart mqtt_avicon.service')
            #         os.system('sudo systemctl stop serial_port.service')

        # continue
    except (OSError, serial.SerialException):
        pass
    except multiprocessing.TimeoutError:
        pass


if __name__ == '__main__':

    p1 = Process(target=listening_from_clients).start()
    p2 = Process(target=server_send_to_client).start()

    if conf.enable_4g == 0: # using WIFI
        print('Using wifi module')
        p3 = Process(target=serial_wifi_sending).start()
    elif conf.enable_4g == 1: # using EC25
        print('Using 4g_module ')
        p3 = Process(target=serial_4g_receive).start()
        time.sleep(5)
        p4 = Process(target=serial_4g_send_at).start()
    elif conf.enable_4g == 2: # using ethernet
        print("Using Ethernet",ip)
        p3 = Process(target=serial_ethernet_sending).start()
    elif conf.enable_4g == 3: # using ubloxAG/RDNIS
        print("Using RDNIS:", ip)
        p3 = Process(target=serial_RDNIS_receive).start()
        time.sleep(5)
        p4 = Process(target=serial_RDNIS_send_at).start()
