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
    time.sleep(1)
    try:
        print("trying to open serial port..")
        ser = serial.Serial(port = '/dev/ttyS0', baudrate = 921600, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)
        break;
    except serial.SerialException:
        print("retrying...")

while True:
    time.sleep(1)
    try:
        print("trying to open 4G port1..")
        ser_4G_port1 = serial.Serial(
                port='/dev/ttyUSB2',
                baudrate=115200,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                bytesize=serial.EIGHTBITS,
                timeout=1
        )
        print("trying to open 4G port2..")
        ser_4G_port2 = serial.Serial(
                port='/dev/ttyUSB3',
                baudrate=115200,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                bytesize=serial.EIGHTBITS,
                timeout=1
        )
        break;
    except serial.SerialException:
        print("4G connecting retrying...")

def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

def listening_from_clients():
    while True:
        # receive from cam and mqtt_avicon
        message, address = sock.recvfrom(1024)
        # print("ip:",address,"data:", binascii.hexlify(message))
        try:
            ser.write(message)
        except serial.SerialException:
            os.system('sudo systemctl restart mqtt_avicon.service')
            os.system('sudo systemctl stop serial_port.service')
def server_send_to_client():
  
    rx_buffer = bytearray()
    while True: 
        # receive from fcu serial port to mqtt_avicon
        try:
            rx_byte = int.from_bytes(ser.read(), byteorder='little', signed=False)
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






print('4g_module_status Broadcast')
def serial_4g_send_at():
    tic = 0
    toc = 0
    while True:
        # internet_lost_handle
        toc = get_utc_time()
        if (toc - tic) > 10000: 

            try:
                print('write port1')
                ser_4G_port1.write(bytes(b'AT+CSQ\r'))
            except serial.SerialException:
                # os.system('sudo reboot')
                print("port1 AT+CSQ failed!")
            # try:
            #     print('write port2')
            #     ser_4G_port2.write(bytes(b'AT+CSQ\r'))
            # except serial.SerialException:
            #     print("port2 AT+CSQ failed!")
                # os.system('sudo reboot')
            # ser_4G.write(bytes(b'AT+COPS?\r'))
            tic = get_utc_time()
        
def serial_4g_receive():
    # mqtt_client1 = mqtt.Client(conf.device_name+"_4g_module_status")
    # mqtt_client1.username_pw_set(username=conf.device_name,password=conf.device_name)
    # mqtt_client1.tls_set('/home/pi/fmc_rpi_scripts/ca.crt')
    # mqtt_client1.connect(conf.broker_address,conf.port,keepalive=20)
    # mqtt_client1.loop_start()

    rx_buffer = bytearray()
    while True: 
        rx_buffer = ser_4G_port1.readline()
        at_command = str(rx_buffer, encoding = "utf-8")
        at_command_info = at_command.split( )


        if len(at_command_info) == 2: # csq len
            if at_command_info[0] == '+CSQ:':
                csq_value = at_command_info[1].split(",")
                print('4G port1: ' + at_command_info[0],csq_value[0],csq_value[1])
                
                send_buff, length = avi.pack_4g_module_info_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,
                                                                int(csq_value[0]),
                                                                int(csq_value[1]),
                                                                0,
                                                                0,
                                                                0,
                                                                0)
                # ser.write(send_buff)
                print(binascii.hexlify(send_buff))
                if conf.is_unix_udp:
                    client1.sendall(send_buff)
                else:
                    client1.sendto(send_buff, client1_address)
                # mqtt_client1.publish(topic="Security/"+conf.device_name+"/mqtt_server/avilink", payload=send_buff, qos=2, retain=False)         
        rx_buffer = bytearray()


        # rx_buffer = ser_4G_port2.readline()
        # at_command = str(rx_buffer, encoding = "utf-8")
        # at_command_info = at_command.split( )


        # if len(at_command_info) == 2: # csq len
        #     if at_command_info[0] == '+CSQ:':
        #         csq_value = at_command_info[1].split(",")
        #         print('4G port2: ' + at_command_info[0],csq_value[0],csq_value[1])
                
        #         send_buff, length = avi.pack_4g_module_info_pkt(avilink.AVILINK_COMPONENT_ID_AVICON_COMPUTER,
        #                                                         int(csq_value[0]),
        #                                                         int(csq_value[1]),
        #                                                         0,
        #                                                         0,
        #                                                         0,
        #                                                         0)
        #         # ser.write(send_buff)
        #         # print(binascii.hexlify(send_buff))
        #         if conf.is_unix_udp:
        #             client1.sendall(send_buff)
        #         else:
        #             client1.sendto(send_buff, client1_address)
        #         # mqtt_client1.publish(topic="Security/"+conf.device_name+"/mqtt_server/avilink", payload=send_buff, qos=2, retain=False)         
        # rx_buffer = bytearray()




if __name__ == '__main__':

    p1 = Process(target=listening_from_clients).start()
    p2 = Process(target=server_send_to_client).start()
    p3 = Process(target=serial_4g_send_at).start()
    p4 = Process(target=serial_4g_receive).start()