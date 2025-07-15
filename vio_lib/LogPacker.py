import avilink
import threading
import time
import os 
import subprocess

class LogPacker(threading.Thread):
	AVICON_SOURCE = "/dev/sdg1"
	AVICON_MOUNT_TARGET = "/mnt/avicon_log_sda"
	WORKSPACE = "/home/avilon/logging_ws"
	ROS_LOGGER_DIR = "/home/avilon/multi_vio_v2_ws/Runtime_Log/"
	
	def __init__(self,mqtt_username,mqtt_client):
		super().__init__()
		self._is_working = False
		
		self.drone_telemetry_sub_topic = "Security/{}/mqtt_server/avilink/data/telemetry".format(mqtt_username)
		self.drone_telemetry_pub_topic = "Security/mqtt_server/{}/avilink/data/telemetry".format(mqtt_username)
  
		self.avi_packet = avilink.AviLinkPacket()
		self.avi = avilink.Monitor()
  
		self.mqtt_client = mqtt_client
		
		self.last_logger_update_time = time.time()
	
	@staticmethod
	def is_mounted(device, mount_point):
		try:
			with open("/proc/mounts", "r") as f:
				for line in f:
					if device in line and mount_point in line:
						return True
			return False
		except Exception as e:
			print(f"Error checking /proc/mounts: {e}")
			return False
	@staticmethod
	def run_command(command, check=True, timeout=None, shell=False):
		"""
		Executes a shell command with subprocess and captures output.

		Args:
			command (list or str): Command to execute. Use a list for shell=False, str for shell=True.
			check (bool): If True, treat non-zero exit as failure. If False, log warning and continue.
			timeout (int, optional): Timeout in seconds.
			shell (bool): If True, run through shell. Use with caution.

		Returns:
			bool: True if command succeeded or check=False. False otherwise.
		"""
		print(f"Executing: {command if isinstance(command, str) else ' '.join(command)}")
		try:
			result = subprocess.run(
				command,
				check=False,
				stdout=subprocess.PIPE,
				stderr=subprocess.PIPE,
				timeout=timeout,
				universal_newlines=True,
				shell=shell
			)

			if result.returncode != 0:
				if result.stdout:
					print(f"Stdout: {result.stdout.strip()}")
				if result.stderr:
					print(f"Stderr: {result.stderr.strip()}")
				if check:
					return False
			else:
				print(result.stdout.strip())
			return True

		except subprocess.TimeoutExpired:
			print(f"Error: Command timed out after {timeout} seconds.")
			return False
		except FileNotFoundError:
			print(f"Error: Command not found: {command}")
			return False
		except Exception as e:
			print(f"Unexpected error: {e}")
			return False
	
	def MqttTelemetryCallback(self,message):
		for b in message.payload:
			if avi.decode(packet,b) == True:
				if packet.op == avilink.AVILINK_OPERATION_BROADCAST:
					if packet.id == avilink.AVILINK_lOGGER_STATUS_ID:
						self.last_logger_update_time = time.time()
	
	def run(self):
		self._is_working = True
  
		#Stage 1: Set the logger to USB mode 
		print("Set the logger to USB mode ...")
		self.last_logger_update_time = time.time()
		avilink_cmd_pkt,avilink_cmd_pkt_len = self.avi.pack_logger_set(1)
		self.mqtt_client.publish(topic = self.drone_telemetry_pub_topic, payload = avilink_cmd_pkt , qos = 2, retain = False)
		op_timer = time.time()
		while time.time()-self.last_logger_update_time < 2:
			if time.time()-op_timer>10:
				print("Logger mode setting timeout reach. exit.")
				break
			time.sleep(0.5)
   
		#Stage 2: Mount logger directory
		print("Mount logger directory ...")
		try:
			os.makedirs(LogPacker.AVICON_MOUNT_TARGET, exist_ok=True)
		except OSError as e:
			print(f"Error: Failed to create directory {LogPacker.AVICON_MOUNT_TARGET}: {e}")
			return
		# Attempt to mount the device
		print(f"Attempting to mount {LogPacker.AVICON_SOURCE} to {LogPacker.AVICON_MOUNT_TARGET}...")
		# The 'sudo' command is used here, so the Python script itself must be run with 'sudo'
		# or the user must have appropriate sudoers configuration for mount/umount without password.
		if LogPacker.is_mounted(LogPacker.AVICON_SOURCE, LogPacker.AVICON_MOUNT_TARGET):
			print(f"Already mounted {LogPacker.AVICON_SOURCE}.")
		else:
			if not LogPacker.run_command(["sudo", "mount", LogPacker.AVICON_SOURCE, LogPacker.AVICON_MOUNT_TARGET],timeout=20):
				return
			print(f"Successfully mounted {LogPacker.AVICON_SOURCE}.")
		
		#Clean up: unmount logger directory
		if LogPacker.is_mounted(LogPacker.AVICON_SOURCE, LogPacker.AVICON_MOUNT_TARGET):
			print(f"Attempting to unmount {LogPacker.AVICON_MOUNT_TARGET}...")
			if not LogPacker.run_command(["sudo", "umount", LogPacker.AVICON_MOUNT_TARGET],timeout=20):
				return

		print("Worker finished work.")
		self._is_working = False

	def is_working(self):
		return self._is_working
	