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
from multiprocessing import Process

conf = configuration.avicon_computer()


def get_utc_time():
    return int(datetime.datetime.now(tz=pytz.utc).timestamp() * 10000)

def on_subscribe(client, userdata, mid, granted_qos):
    print("subcribe : ", client,userdata,mid,granted_qos)
    
def on_message(client, userdata, message):
    # print("message topic: ", message.topic)
    if message.topic == 'Security/system_info/time':
        client.server_latency = get_utc_time()-int(message.payload)
        client.server_alive = True

        # print('latency:',abs(client.server_latency))
    else:
        if conf.is_unix_udp:
            udp_client1.sendall(message.payload)
        else:
            udp_client1.sendto(message.payload,udp_client1_address)
        # print("message received: ", binascii.hexlify(message.payload))

# run thread1
def listening_from_clients(client):
    num_of_bytes = 0
    rx_buffer = bytearray()
    while True:
        # receive from cam and mqtt_avicon
        for i in range(0, 200):
            rx_byte, address = sock.recvfrom(1024) 
            rx_buffer += rx_byte
            # rx_buffer.append(int.from_bytes(rx_byte, byteorder='little', signed=False))
            num_of_bytes += len(rx_byte)

        if num_of_bytes >= 200 - 1:
            print(num_of_bytes)
            print(binascii.hexlify(rx_buffer))
            client.publish(topic="Security/"+conf.device_name+"/mqtt_server/avilink", payload=rx_buffer, qos=0, retain=False)
            rx_buffer= bytearray()
            num_of_bytes = 0

        # internet_lost_handle
        client.toc = get_utc_time()
        if (client.toc - client.tic) > 50000: 
            # check internet or server every 5s
            # because ffmpeg reconnect time = 4s
            client.tic = get_utc_time()
            if not mqtt_client1.server_alive:
                print('server_timout or dead or internet lost')
                os.system('sudo systemctl restart video_streaming_webcam.service')
                os.system('sudo systemctl restart video_streaming.service')
                os.system('sudo systemctl restart avision.service')
                os.system('sudo systemctl restart mqtt_avicon.service')
            client.server_alive = False
    
# run thread2
def internet_lost_handle():
    while True:
        mqtt_client1.toc = get_utc_time()
        if (mqtt_client1.toc - mqtt_client1.tic) > 50000: 
            # check internet or server every 5s
            # because ffmpeg reconnect time = 4s
            mqtt_client1.tic = get_utc_time()
            if not mqtt_client1.server_alive:
                print('server_timout or dead or internet lost')
                os.system('sudo systemctl restart video_streaming_webcam.service')
                os.system('sudo systemctl restart video_streaming.service')
                os.system('sudo systemctl restart avision.service')
                os.system('sudo systemctl restart mqtt_avicon.service')
                # os.system('sudo reboot')
            mqtt_client1.server_alive = False

# start serial port service
os.system('sudo systemctl restart serial_port.service')
# start internal commmunication service
if conf.is_unix_udp:
    #create mqtt avicon udp rx
    server_address = '/dev/shm/mqtt_avicon_server'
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
    udp_client1_address = '/dev/shm/serial_server'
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

# start mqtt service
mqtt_client1 = mqtt.Client(conf.device_name)
mqtt_client1.username_pw_set(username=conf.device_name,password=conf.device_name)
mqtt_client1.tls_set('/home/pi/fmc_rpi_scripts/ca.crt')
mqtt_client1.on_message = on_message
mqtt_client1.on_subscribe = on_subscribe
mqtt_client1.connect(conf.broker_address,conf.port,keepalive=20)

mqtt_client1.subscribe("Security/mqtt_server/"+conf.device_name+"/avilink")
mqtt_client1.subscribe("Security/landing_platform")
mqtt_client1.subscribe("Security/system_info/time")

mqtt_client1.loop_start()
mqtt_client1.server_alive = True
mqtt_client1.server_latency = 0 
mqtt_client1.tic = 0
mqtt_client1.toc = 0 


mqtt_client1.tic = get_utc_time()
print('Starting rounting fcu -> server')
listening_from_clients(mqtt_client1)
# if __name__ == '__main__':
#     # Process(target=internet_lost_handle).start()
#     Process(target=listening_from_clients(client)).start()

# print('Stop loop')
# mqtt_client1.loop_stop()






