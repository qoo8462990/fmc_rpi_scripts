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

#Get CPU temperature using 'vcgencmd measure_temp'                                      
def measure_temp():
    temp = os.popen('vcgencmd measure_temp').readline()
    return(temp.replace("temp=","").replace("'C\n",""))


conf = configuration.avicon_computer()
avi = avilink.Monitor() 


# start internal commmunication service
if conf.is_unix_udp:
    # Create serial port rx
    server_address = '/dev/shm/serial_server'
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
    client1_address = '/dev/shm/mqtt_avicon_server'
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

print("start running!")
while True:
    try:
        print("trying to open serial port..")
        ser = serial.Serial(port = '/dev/ttyS0', baudrate = 921600, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)
        break;
    except serial.SerialException:
        print("retrying...")


if conf.enable_4g:
    rx_buffer = bytearray()
    # ckeck 4g uart port
    for i in range(2,5):
        try:
            
            check_usb_name = '/dev/ttyUSB'+str(i)
            print("trying to open 4G ", check_usb_name)
            if os.path.exists(check_usb_name):
                ser_try_4G_port1 = serial.Serial(
                    port=check_usb_name,
                    baudrate=115200,
                    parity=serial.PARITY_NONE,
                    stopbits=serial.STOPBITS_ONE,
                    bytesize=serial.EIGHTBITS,
                    write_timeout = 1,
                    timeout=1)
                ser_try_4G_port1.flush();
                ser_try_4G_port1.write(bytes(b'AT+CSQ\r'))
            
                rx_buffer = ser_try_4G_port1.read()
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

    # ser_try_4G_port1.flush()
    # ser_try_4G_port1.write(bytes(b'ATE0\r'))
    # while True:
    #     time.sleep(0.2)
    #     rx_buffer = ser_try_4G_port1.readline()
    #     at_command = str(rx_buffer, encoding = "utf-8")
    #     break

    # ser_try_4G_port1.flush()
    # ser_try_4G_port1.readline()
    
    # try_times = 0
    # ser_try_4G_port1.write(bytes(b'AT+CGSN\r'))
    # while True:
    #     time.sleep(0.2)
    #     rx_buffer = ser_try_4G_port1.readline()
    #     at_command = str(rx_buffer, encoding = "utf-8")
    #     print(try_times,at_command)

    #     at_command_info = at_command.split( )
    #     if try_times > 20:
    #         print("ME ERROR")
    #         ser_try_4G_port1.write(bytes(b'AT+QPOWD\r'))
    #         if conf.enable_4g_reconnect:
    #             os.system('sudo reboot')
    #         else:
    #             os.system('sudo systemctl restart mqtt_avicon.service')
    #             os.system('sudo systemctl stop serial_port.service')

    #     if len(at_command_info) == 1:
    #         if at_command_info[0] != 'OK':
    #             IMEI = int(at_command_info[0])
    #             print("IMEI:",IMEI)
    #             break;
    #         else:
    #             ser_try_4G_port1.flush()
    #             try_times = try_times+1
    #     else:
    #         ser_try_4G_port1.flush()
    #         try_times = try_times+1
    #     pass

    # try_times = 0
    # ser_try_4G_port1.flush()
    
    # ser_try_4G_port1.write(bytes(b'AT+CIMI\r'))
    # while True:
    #     time.sleep(0.2)
    #     rx_buffer = ser_try_4G_port1.readline()
    #     at_command = str(rx_buffer, encoding = "utf-8")

    #     print(try_times,at_command)
    #     at_command_info = at_command.split( )
    #     if try_times > 20:
    #         print("ME ERROR")
    #         ser_try_4G_port1.write(bytes(b'AT+QPOWD\r'))
    #         if conf.enable_4g_reconnect:
    #             os.system('sudo reboot')
    #         else:
    #             os.system('sudo systemctl restart mqtt_avicon.service')
    #             os.system('sudo systemctl stop serial_port.service')

    #     if len(at_command_info) == 1:
    #         if at_command_info[0] != 'OK':
    #             CIMI = int(at_command_info[0])
    #             print("CIMI:",CIMI)
    #             break;
    #         else:
    #             ser_try_4G_port1.flush()
    #             try_times = try_times+1
    #     else:
    #         ser_try_4G_port1.flush()
    #         try_times = try_times+1
    #     pass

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
    GPIO_PIN_U1_TX = 23
    GPIO_PIN_U1_TX_ledState = False
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO.output(GPIO_PIN_U1_TX, GPIO_PIN_U1_TX_ledState)

    while True:
        # receive from cam and mqtt_avicon
        message, address = sock.recvfrom(1024)
        # print("ip:",address,"data:", binascii.hexlify(message))
        try:
            ser.write(message)
            GPIO_PIN_U1_TX_ledState = not GPIO_PIN_U1_TX_ledState
            GPIO.output(GPIO_PIN_U1_TX, GPIO_PIN_U1_TX_ledState)
        except serial.SerialException:
            os.system('sudo systemctl restart mqtt_avicon.service')
            os.system('sudo systemctl stop serial_port.service')
def server_send_to_client():

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_RX = 27
    GPIO_PIN_U1_RX_ledState = False
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)
    GPIO.output(GPIO_PIN_U1_RX, GPIO_PIN_U1_RX_ledState)
  
    rx_buffer = bytearray()
    while True: 
        # receive from fcu serial port to mqtt_avicon
        try:
            rx_byte = int.from_bytes(ser.read(), byteorder='little', signed=False)
            GPIO_PIN_U1_RX_ledState = not GPIO_PIN_U1_RX_ledState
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



def serial_wifi_sending():
    # stop 4g service
    os.system('sudo systemctl stop 4g_online.service')

    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_TX = 23
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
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
    while True:
        # internet_lost_handle
        toc = get_utc_time()
        if (toc - tic) > 10000: 

            # closing led while data idle @tx rx
            GPIO.output(GPIO_PIN_U1_TX, False)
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
                    print (wireless_interface,ip,dbm,quality)
                    send_buff, length = avi.pack_internet_info_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,
                                                convertIpToInt(ip),
                                                conf.enable_4g,
                                                abs(dbm),
                                                quality,
                                                0)
                    # route internet status to flight control
                    ser.write(send_buff)

                    send_buff, length = avi.pack_computer_module_status_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,
                                                conf.version,
                                                conf.device_name,
                                                " ",
                                                " ",
                                                measure_temp(),
                                                " ",
                                                " ",
                                                " ",
                                                " ")

                    # # route internet status to flight control
                    # # ser.write(send_buff)

                    if conf.is_unix_udp:
                        client1.sendall(send_buff)
                    else:
                        client1.sendto(send_buff, client1_address)
                        
                else:
                    print ('Not in range or no Wi-Fi signal.')
            except OSError:
                print ('Not in range or no Wi-Fi signal.')
            
            tic = get_utc_time()


def serial_4g_send_at():
    # os.system('sudo systemctl stop dhcpcd.service')


    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_U1_TX = 23
    GPIO.setup(GPIO_PIN_U1_TX,GPIO.OUT)
    GPIO_PIN_U1_RX = 27
    GPIO.setup(GPIO_PIN_U1_RX,GPIO.OUT)

    tic = 0
    toc = 0
    while True:
        # internet_lost_handle
        toc = get_utc_time()
        if (toc - tic) > 10000: 

            ser_try_4G_port1.write(bytes(b'AT+CSQ\r'))
            ser_try_4G_port1.write(bytes(b'AT+CPIN?\r'))
         
            # closing led while data idle @tx rx
            GPIO.output(GPIO_PIN_U1_TX, False)
            GPIO.output(GPIO_PIN_U1_RX, False)
         

            tic = get_utc_time()
        
def serial_4g_receive():

    rx_buffer = bytearray()

    # set echo mode
    ser_try_4G_port1.flush()
    ser_try_4G_port1.write(bytes(b'ATE0\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = ser_try_4G_port1.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        break

    ser_try_4G_port1.flush()
    ser_try_4G_port1.readline()
    
    # request IMEI
    try_times = 0
    ser_try_4G_port1.write(bytes(b'AT+CGSN\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = ser_try_4G_port1.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        print(try_times,at_command)

        at_command_info = at_command.split( )
        if try_times > 20:
            print("ME ERROR")
            ser_try_4G_port1.write(bytes(b'AT+QPOWD\r'))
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
                ser_try_4G_port1.flush()
                try_times = try_times+1
        else:
            ser_try_4G_port1.flush()
            try_times = try_times+1
        pass

    try_times = 0
    ser_try_4G_port1.flush()
    
    # request CIMI
    ser_try_4G_port1.write(bytes(b'AT+CIMI\r'))
    while True:
        time.sleep(0.2)
        rx_buffer = ser_try_4G_port1.readline()
        at_command = str(rx_buffer, encoding = "utf-8")

        print(try_times,at_command)
        at_command_info = at_command.split( )
        if try_times > 20:
            print("ME ERROR")
            ser_try_4G_port1.write(bytes(b'AT+QPOWD\r'))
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
                ser_try_4G_port1.flush()
                try_times = try_times+1
        else:
            ser_try_4G_port1.flush()
            try_times = try_times+1
        pass

    # start 4g signal
    while True: 
        rx_buffer = ser_try_4G_port1.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split( )
        print(at_command)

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

                send_buff, length = avi.pack_internet_info_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,
                                                                0,
                                                                conf.enable_4g,
                                                                rssi,
                                                                err_bit_rate,
                                                                0)
                # route internet status to flight control
                ser.write(send_buff)
                
                send_buff, length = avi.pack_computer_module_status_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,
                                            conf.version,
                                            conf.device_name,
                                            IMEI,
                                            CIMI,
                                            measure_temp(),
                                            " ",
                                            " ",
                                            " ",
                                            " ")
                # route internet status to flight control

                if conf.is_unix_udp:
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)
           
        elif len(at_command_info) == 3: # CM ERROR MSG 
            if at_command_info[0] == '+CME' and at_command_info[1] == 'ERROR:':
                print('sim card error')
                ser_try_4G_port1.write(bytes(b'AT+QPOWD\r'))
                if conf.enable_4g_reconnect:
                    os.system('sudo reboot')
                else:
                    os.system('sudo systemctl restart deploy.service')
        
        rx_buffer = bytearray()





def cleanup_function():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO_PIN_CM = 12
    GPIO.setup(GPIO_PIN_CM,GPIO.OUT)
    GPIO.output(GPIO_PIN_CM, False)
    
    GPIO.setmode(GPIO.BCM)
    GPIO_PIN_MQ = 17
    GPIO.setup(GPIO_PIN_MQ,GPIO.OUT)
    GPIO.output(GPIO_PIN_MQ, False)

atexit.register(cleanup_function)

if __name__ == '__main__':

    p1 = Process(target=listening_from_clients).start()
    p2 = Process(target=server_send_to_client).start()

    if conf.enable_4g:
        print('4g_module_status Broadcast')
        p4 = Process(target=serial_4g_receive).start()
        time.sleep(5)
        p3 = Process(target=serial_4g_send_at).start()
    else:
        print('wifi mode Broadcast')
        p5 = Process(target=serial_wifi_sending).start()

