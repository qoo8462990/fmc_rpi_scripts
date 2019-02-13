import os
import socket
import sys
import binascii
import time
import serial
import configuration
from multiprocessing import Process

conf = configuration.avicon_computer()
ser = serial.Serial(port = '/dev/avilink_serial', baudrate = 1000000, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)

def listening_from_clients():
    while True:
        # receive from cam and mqtt_avicon
        message, address = sock.recvfrom(1024)
        print("ip:",address,"data:", message)
        ser.write(message)

def server_send_to_client():
    rx_buffer = bytearray()
    while True: 
        # receive from fcu serial port to mqtt_avicon
        rx_byte = int.from_bytes(ser.read(), byteorder='little', signed=False)
        rx_buffer.append(rx_byte);
        if conf.is_unix_udp:
            client1.sendall(rx_buffer)
        else:
            client1.sendto(rx_buffer, client1_address)
        # print(binascii.hexlify(rx_buffer))
        rx_buffer = bytearray()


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


if __name__ == '__main__':
    Process(target=listening_from_clients).start()
    Process(target=server_send_to_client).start()
