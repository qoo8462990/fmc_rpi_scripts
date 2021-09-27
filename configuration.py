import os
def replace_line(file_name, line_num, text):
    lines = open(file_name, 'r').readlines()
    lines[line_num] = text
    out = open(file_name, 'w+')
    out.writelines(lines)
    out.close()

def getserial():
	# Extract serial from cpuinfo file
	cpuserial = "0000000000000000"
	try:
		f = open('/proc/cpuinfo','r')
		for line in f:
			if line[0:6]=='Serial':
				cpuserial = line[10:26]
		f.close()
	except:
	  cpuserial = "ERROR000000000"
	
	return cpuserial

f=open('/home/avilon/fmc_rpi_scripts/configuration/configuration')
lines=f.readlines()

_device_name = lines[0].split('\n')
_broker_address = lines[1].split('\n')

os.system('sudo chmod u+x /dev/shm/configuration/configuration')
# replace_line('/dev/shm/configuration/configuration', 0, _device_name[0] + getserial()+"\n")

print(_device_name[0] + getserial())

class avicon_computer:
	verbose = 0
	def __init__(self):
		self.version_code = 2
		self.version = "2.9-OS10"
		self.device_name = _device_name[0] + getserial()
		self.broker_address = _broker_address[0]
		self.port = 8883
		self.is_unix_udp = 1 # unix_udp = 1 inet_udp = 0
		self.enable_4g = 3 # WIFI=0, 4G=1, Ethernet =2, RNDIS =3
		self.enable_4g_reconnect = 1 # yes = 1 no = 0

