class avicon_computer:
	verbose = 0
	def __init__(self):
		self.broker_address = "dronenet-tw.avilon.io"
		self.port = 8883
		self.device_name = "avicon1"
		self.is_unix_udp = 1 # unix_udp = 1 inet_udp = 0
