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
        client1.sendall(rx_buffer)
        rx_buffer = bytearray()


# Create a UDS Server
server_address = '/home/pi/fmc_rpi_scripts/serial_server'
# Make sure the socket does not already exist
try:
    os.unlink(server_address)
except OSError:
    if os.path.exists(server_address):
        raise

sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
sock.bind(server_address)

time.sleep(5)

# Create a UDS socket
client1 = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
client1_address = '/home/pi/fmc_rpi_scripts/mqtt_avicon_server'
try:
    client1.connect(client1_address)
except socket.error as msg:
    print(msg)
    sys.exit(1)
print('connecting to {}'.format(client1_address))

if __name__ == '__main__':
    Process(target=listening_from_clients).start()
    Process(target=server_send_to_client).start()
