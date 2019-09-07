f=open('/home/pi/fmc_rpi_scripts/configuration')
lines=f.readlines()

_device_name = lines[0].split('\n')
_broker_address = lines[1].split('\n')

class avicon_computer:
	verbose = 0
	def __init__(self):
		self.device_name = _device_name[0]
		self.broker_address = _broker_address[0]
		self.port = 8883
		self.is_unix_udp = 0 # unix_udp = 1 inet_udp = 0
		self.enable_4g = 1 # yes/4G = 1 , no/WIFI = 0
		self.enable_4g_reconnect = 1 # yes = 1 no = 0

