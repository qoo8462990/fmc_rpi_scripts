import os
import socket
import sys
import binascii
import time
import serial
from multiprocessing import Process

ser = serial.Serial(port = '/dev/ttyUSB0', baudrate = 1000000, bytesize = serial.EIGHTBITS, parity = serial.PARITY_NONE, stopbits = serial.STOPBITS_ONE)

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
        client1.sendto(rx_buffer, client1_address)
        print(binascii.hexlify(rx_buffer))
        rx_buffer = bytearray()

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
