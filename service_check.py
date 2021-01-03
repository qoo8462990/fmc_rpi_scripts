import os
import time
import configuration

os.system('sudo systemctl stop ntrip_client.service')
os.system('sudo systemctl stop rtk_rover_correction.service')

conf = configuration.avicon_computer()
        
if conf.enable_4g == 1:
    time.sleep(20)
    while True:
        time.sleep(1)
        print('4g_check device')
        # 4g device disconnect check
        _4g_avlive_port1 = os.path.exists('/dev/ttyUSB1')
        _4g_avlive_port2 = os.path.exists('/dev/ttyUSB2')
        _4g_avlive_port3 = os.path.exists('/dev/ttyUSB3')
        print(_4g_avlive_port1)
        print(_4g_avlive_port2)
        print(_4g_avlive_port3)
        if _4g_avlive_port1 == False or _4g_avlive_port2 == False or _4g_avlive_port3 == False:
            print('4g usb disconnect')
            if conf.enable_4g_reconnect:
                os.system('sudo reboot')

elif conf.enable_4g == 3:
    time.sleep(10)
    while True:
        time.sleep(1)
        print('4g_check device')
        # 4g device disconnect check
        _4g_avlive_port1 = os.path.exists('/dev/ttyACM0')
        _4g_avlive_port2 = os.path.exists('/dev/ttyACM1')
        _4g_avlive_port3 = os.path.exists('/dev/ttyACM2')
        print(_4g_avlive_port1)
        print(_4g_avlive_port2)
        print(_4g_avlive_port3)
        if _4g_avlive_port1 == False and _4g_avlive_port2 == False and _4g_avlive_port3 == False:
            print('RDNIS disconnect')
            if conf.enable_4g_reconnect:
                os.system('sudo reboot')
else:
    while True:
        time.sleep(1)
        print('wifi check device')

