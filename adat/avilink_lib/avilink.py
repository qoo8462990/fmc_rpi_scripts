import binascii
import crcmod
from struct import *
import attr
from enum import Enum


verbose = 0
AVILINK_HEADER = 0x07
AVILINK_OPERATION_COMMAND = 0xAA
AVILINK_OPERATION_RESPONSE = 0xAB
AVILINK_OPERATION_BROADCAST = 0xAC
AVILINK_PARSE_STATE_IDLE = 0
AVILINK_PARSE_STATE_GOT_START= 1
AVIAVILINK_PARSE_STATE_GOT_OP = 2
AVILINK_PARSE_STATE_GOT_LENGTH_LOW_BYTE = 4
AVILINK_PARSE_STATE_GOT_LENGTH_HIGH_BYTE = 5
AVILINK_PARSE_STATE_GOT_SENDER_ID = 6
AVILINK_PARSE_STATE_GOT_RECIEVER_ID = 7
AVILINK_PARSE_STATE_GOT_COUNTS = 8
AVILINK_PARSE_STATE_GOT_PACKET_ID = 9
AVILINK_PARSE_STATE_GOT_PAYLOAD = 10
AVILINK_PARSE_STATE_GOT_CRC32 = 11
AVILINK_HEADER_LEN = 8
AVILINK_ID_BYTE_IDX = 6
AVILINK_PAYLOAD_IDX = 8
AVILINK_GPS_STATUS_ID = 5
AVILINK_HEARTBEAT_ID = 1
AVILINK_CRC32_LEN = 4

AVILINK_COMPONENT_ID_APP = 0xFF
AVILINK_COMPONENT_ID_PC	 =	0xFE
AVILINK_COMPONENT_ID_AVICON = 	0x01
AVILINK_COMPONENT_ID_NONE	=	0x00
AVILINK_COMPONENT_ID_PCU	=	0x02
AVILINK_COMPONENT_ID_DV	= 0x03
AVILINK_COMPONENT_ID_RGB_Panel = 0x04
AVILINK_COMPONENT_ID_Landing_Platform =0x05
AVILINK_COMPONENT_ID_IMU_CALIBRATOR = 0x06
AVILINK_COMPONENT_ID_AVICON_COMPUTER = 0x07
AVILINK_COMPONENT_ID_AVISION = 0x08
AVILINK_COMPONENT_ID_RTK_STATION = 0x09


AVILINK_REQ_FW_UPDATE_LEN = 4
AVILINK_REQ_FW_UPDATE_ID = 6
AVILINK_RES_FW_UPDATE_ID = 7
AVILINK_REQ_FW_TRANSFER_INIT_ID = 7
AVILINK_REQ_FW_TRANSFER_PAYLOAD_ID = 8
AVILINK_REQ_PARAMETER_ID = 1

AVILINK_HEARTBEAT_PKT_ID = 1
AVILINK_SET_PARAMETER_ID = 2
AVILINK_SAVE_TO_ROM = 3
AVILINK_LINK_ATTITUDE_DATA_ID = 4
AVILINK_LINK_GPS_STATUS_ID = 5
AVILINK_HEARTBEAT_PKT_LEN = 8
AVILINK_ATTITUDE_DATA_LEN = 12
AVILINK_CMD_LOGGER_INFO_ID = 19
AVILINK_PING_LATENCY_PKT_ID = 21
AVILINK_SET_CAMERA_RESOLUTION_ID = 24
AVILINK_GPS_RAW_PKT_ID = 25
AVILINK_SET_RTK_CORRECTION_BASE_ID = 26
AVILINK_SET_AUDIO_CONTROL_ID = 32
AVILINK_CMD_REQUEST_FC_VER_AND_ID = 28
AVILINK_RESP_REQUEST_FC_VER_AND_ID = 28
AVILINK_MAG_RAW_PKT_ID = 30
AVILINK_lOGGER_STATUS_ID=32
AVILINK_INTERNET_INFO_PKT_ID = 35
AVILINK_COMPUTER_MODULE_CONTROL = 36
AVILINK_FC_LOG = 39
AVILINK_GPS_RAW_PKT_LEN =  40
AVILINK_COMPUTER_MODULE_STATUS_PKT_ID = 50
AVILINK_CMD_SHUTTER_CONTROL_ID = 40
AVILINK_WAYPOINT_TRIGGER = 241
AVILINK_WAYPOINT_UPLOAD = 242
AVILINK_WAYPOINT_RESET_ID  = 245
AVILINK_DRONE_STATUS_API_ID = 80
AVILINK_EXTERNAL_MODULE_CONTROL_ID = 53
AVILINK_MISSION_CONTROL_ID = 14
AVILINK_SET_FLIGHT_MODE_ID =22
AVILINK_TAP_TO_GO_SET_POINT_ID = 12
AVILINK_TAKEOFF_LANDING_CONTROL_ID = 13

class VariableType(Enum):
    UINT8 = 0
    INT8 = 1
    UINT16 = 2
    INT16 = 3
    UINT32 = 4
    INT32 = 5
    FLOAT = 6

    def get_value(self):
        return self.value


@attr.s
class AviLinkPacket(object):
	crc32 = attr.ib(type=int, default =0)
	start = attr.ib(type=int, default =0)
	op= attr.ib(type=int, default =0)
	length= attr.ib(type=int, default =0)
	sender_id= attr.ib(type=int, default =0)
	receiver_id= attr.ib(type=int, default =0)
	id= attr.ib(type=int, default =0)
	payload = attr.ib(type=bytearray, default =0)

class Monitor:

	verbose = 0

	 
	def __init__(self):
		self.parser_state = AVILINK_PARSE_STATE_IDLE;
		self.payload_length =0
		self.buffer=[]
		self.queue_buff=bytearray()
		self.idx = 0
		self.crc32_func = crcmod.mkCrcFun(0x104c11db7, initCrc=0xFFFFFFFF, xorOut=0, rev=False)
		self.op = AVILINK_OPERATION_COMMAND
		self.sender = AVILINK_COMPONENT_ID_NONE
		self.receiver = AVILINK_COMPONENT_ID_NONE
		self.length =0
		self.counts = 0
	def crc32_padding(self,data):

		if len(data)%4 == 0 :
			return data
		elif len(data)%4 == 1:
			return data+bytearray(b'\x00\x00\x00')
		elif len(data)%4 == 2:
			return data+bytearray(b'\x00\x00')
		elif len(data)%4 == 3:
			return data+bytearray(b'\x00')
		else:
			print("error!")
			return data	

	def decode(self, packet, b):

		if isinstance(packet,AviLinkPacket) is not True:
			print("error")
		#print(binascii.hexlify(b.to_bytes(1,byteorder='little', signed=False)),end = " ")
		ret = False
		if self.parser_state == AVILINK_PARSE_STATE_IDLE:
			if b == AVILINK_HEADER:
				self.parser_state = AVILINK_PARSE_STATE_GOT_START
				self.idx = 0
				self.buffer= bytearray()
				self.buffer.append(b)
				self.idx = self.idx +1
				
				
			if verbose == 1:
				print("AVILINK_PARSE_STATE_IDLE")

		elif self.parser_state == AVILINK_PARSE_STATE_GOT_START:
			if (b == AVILINK_OPERATION_COMMAND) or (b ==AVILINK_OPERATION_RESPONSE) or (b ==AVILINK_OPERATION_BROADCAST):
				self.parser_state = AVIAVILINK_PARSE_STATE_GOT_OP
				self.buffer.append(b)
				self.idx = self.idx + 1
				
			else:
				self.parser_state = AVILINK_PARSE_STATE_IDLE
			if verbose == 1:
				print("AVILINK_PARSE_STATE_GOT_START")	

		elif self.parser_state == AVIAVILINK_PARSE_STATE_GOT_OP:

			self.parser_state = AVILINK_PARSE_STATE_GOT_LENGTH_LOW_BYTE;
			self.buffer.append(b)
			self.idx = self.idx +1
			if verbose == 1:
				print("AVIAVILINK_PARSE_STATE_GOT_OP")

		elif self.parser_state == AVILINK_PARSE_STATE_GOT_LENGTH_LOW_BYTE:

			self.parser_state = AVILINK_PARSE_STATE_GOT_LENGTH_HIGH_BYTE;
			self.buffer.append(b)
			self.payload_length = int.from_bytes( self.buffer[2:4], byteorder='little', signed=False)
			self.idx = self.idx +1
			if verbose == 1:
				print("AVILINK_PARSE_STATE_GOT_LENGTH_LOW_BYTE")

		elif self.parser_state == AVILINK_PARSE_STATE_GOT_LENGTH_HIGH_BYTE:

			if verbose == 1:
				print("AVILINK_PARSE_STATE_GOT_LENGTH_HIGH_BYTE")

			if (self.payload_length != 0) and (self.payload_length <= 2100) :
				self.buffer.append(b)
				self.idx = self.idx + 1

			if self.idx >= (AVILINK_HEADER_LEN + AVILINK_CRC32_LEN + self.payload_length):
				if self.verbose == 1:
					print("Check CRC")
				self.packet_crc32 = self.crc32_func(self.crc32_padding(self.buffer[1:self.payload_length+AVILINK_HEADER_LEN])).to_bytes(4,byteorder='little', signed=False)
				self.idx =0
				self.parser_state = AVILINK_PARSE_STATE_IDLE


				if self.packet_crc32 == self.buffer[AVILINK_HEADER_LEN +self.payload_length:AVILINK_HEADER_LEN +self.payload_length+4]:
					if verbose == 1:
						print("get packet")
						print("buffer:",self.buffer)
						print("id ",self.buffer[AVILINK_ID_BYTE_IDX] )

				
					packet.crc32		= self.packet_crc32
					packet.start		= AVILINK_HEADER
					packet.op 			= self.buffer[1]
					packet.length 		= self.payload_length
					packet.sender_id	= self.buffer[4]
					packet.receiver_id	= self.buffer[5]
					packet.id	= self.buffer[6]
					packet.payload		= self.buffer[AVILINK_PAYLOAD_IDX:-4]
					ret =True



				else:
					# print("error",binascii.hexlify(self.buffer))
					
					self.parser_state = AVILINK_PARSE_STATE_IDLE
					self.idx =0

		return ret




	def return_pack(self,pkt):
		packet.crc32		= 1
		packet.start		= 2
		packet.op 			= 3
		packet.length 		= 4
		packet.sender_id	= 5
		packet.receiver_id	= 6
		packet.id	= 7
		packet.payload		= []
	def finalize_packet(self, op, length, sender_id, receiver_id, packet_id, counts, payload):

		final = bytearray(AVILINK_HEADER.to_bytes(1,byteorder='little', signed=False))+\
		bytearray(op.to_bytes(1,byteorder='little', signed=False))+\
		bytearray(length.to_bytes(2, byteorder='little', signed=False))+\
		bytearray(sender_id.to_bytes(1,byteorder='little', signed=False))+\
		bytearray(receiver_id.to_bytes(1,byteorder='little', signed=False))+\
		bytearray(packet_id.to_bytes(1,byteorder='little', signed=False))+\
		bytearray((counts).to_bytes(1,byteorder='little', signed=False)) +\
		payload

		crc32 = self.crc32_func(self.crc32_padding(final[1:])).to_bytes(4,byteorder='little', signed=False)
		final += crc32
		return final, len(final)

	pack_heartbeat_cnt = 0				
	def pack_heartbeat(self,comonpent_id, system_time, state,  error, uav_type):

		print("heartbeat cnt",self.pack_heartbeat_cnt)
		self.pack_heartbeat_cnt+=1
		if self.pack_heartbeat_cnt >255:
			self.pack_heartbeat_cnt = 0

			

		payload = bytearray(pack("<IHBB",system_time,error,state,uav_type))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_HEARTBEAT_ID,
							self.pack_heartbeat_cnt, 
							payload)
		return final_packet, length

	
	pack_attitude_cnt = 0				
	def pack_attitude_data(self,comonpent_id, roll, pitch, yaw):

		self.pack_attitude_cnt+=1
		if self.pack_attitude_cnt >255:
			self.pack_attitude_cnt = 0
			

		payload = bytearray(pack("<fff",roll,pitch,yaw))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_LINK_ATTITUDE_DATA_ID,
							self.pack_attitude_cnt, 
							payload)
		return final_packet, length

	pack_gps_status_cnt = 0
	def pack_gps_status(self,comonpent_id,lat,lon,alt,pacc,fix_type,numsv):
# 		int32_t	lat
# int32_t	lon
# float	alt
# int32_t	pAcc
# uint8_t	fix_type
# uint8_t	numsv
		self.pack_gps_status_cnt+=1
		if self.pack_gps_status_cnt >255:
			self.pack_gps_status_cnt = 0


		payload = bytearray(pack("<iifIBB",lat,lon,alt,pacc,fix_type,numsv))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_LINK_GPS_STATUS_ID,
							self.pack_gps_status_cnt, 
							payload)
		return final_packet, length

	pack_gps_raw_cnt = 0
	def pack_gps_raw_pkt(self,
								comonpent_id,
								itow,
								lon,
								lat,
								hMSL,
								hAcc,
								velN,
								velE,
								velD,
								pAcc,
								vAcc,
								numSV,
								gpsFix):

		self.pack_gps_raw_cnt+=1
		if self.pack_gps_raw_cnt >255:
			self.pack_gps_raw_cnt = 0
		
   	# uint32_t 	itow;
   	# int32_t 	lon;
   	# int32_t 	lat;
   	# int32_t 	hMSL;
   	# uint32_t 	hAcc;
   	# int32_t 	velN;
   	# int32_t 	velE;
   	# int32_t 	velD;
   	# uint32_t	pAcc;
   	# uint32_t 	vAcc;
   	# uint8_t 	numSV;
   	# uint8_t 	gpsFix;

		payload = bytearray(pack("<IiiiIiiiIIBB",
								itow,
								lon,
								lat,
								hMSL,
								hAcc,
								velN,
								velE,
								velD,
								pAcc,
								vAcc,
								numSV,
								gpsFix))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_GPS_RAW_PKT_ID,
							self.pack_gps_raw_cnt, 
							payload)
		return final_packet, length
	pack_mag_raw_cnt = 0
	def pack_mag_raw_pkt(self,
								comonpent_id,
								heading_no_cali,
								x,
								y,
								z):

		self.pack_mag_raw_cnt+=1
		if self.pack_mag_raw_cnt >255:
			self.pack_mag_raw_cnt = 0

		payload = bytearray(pack("<fhhh",
								heading_no_cali,
								x,
								y,
								z))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_MAG_RAW_PKT_ID,
							self.pack_mag_raw_cnt, 
							payload)
		return final_packet, length

	pack_ping_latency_cnt = 0
	def pack_ping_latency_pkt(self,comonpent_id,resp):

		self.pack_ping_latency_cnt+=1
		if self.pack_ping_latency_cnt >255:
			self.pack_ping_latency_cnt = 0

		payload = bytearray(pack("<B",resp))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_RESPONSE,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_PING_LATENCY_PKT_ID,
							self.pack_ping_latency_cnt, 
							payload)
		return final_packet, length


	pack_internet_info_cnt = 0
	def pack_internet_info_pkt(self,
								comonpent_id,
								ip,
								internet_type,
								rssi,
								channel_bit_err_rate,
								internet_device_voltage):

		self.pack_internet_info_cnt+=1
		if self.pack_internet_info_cnt >255:
			self.pack_internet_info_cnt = 0

		payload = bytearray(pack("<IBBBH",
								ip,
								internet_type,
								rssi,
								channel_bit_err_rate,
								internet_device_voltage))


		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_INTERNET_INFO_PKT_ID,
							self.pack_internet_info_cnt, 
							payload)
		return final_packet, length

	pack_computer_module_status_cnt = 0
	def pack_computer_module_status_pkt(self,
								comonpent_id,
								version,
								serial,
								imei,
								cimi,
								temperature,
								reserved1,
								reserved2,
								reserved3,
								reserved4):

		self.pack_computer_module_status_cnt+=1
		if self.pack_computer_module_status_cnt >255:
			self.pack_computer_module_status_cnt = 0

		str_string = "".join([str(version),",",
							  str(serial),",",
							  str(imei),",",
							  str(cimi),",",
							  str(temperature),",",
							  str(reserved1),",",
							  str(reserved2),",",
							  str(reserved3),",",
							  str(reserved4)])

		# payload= bytearray(str_string.encode())
		payload = bytearray(str_string.encode('ascii'))
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_COMPUTER_MODULE_STATUS_PKT_ID,
							self.pack_computer_module_status_cnt, 
							payload)

		return final_packet, length

	pack_set_camera_resolution_cnt = 0
	def pack_set_camera_resolution_pkt(self,
								comonpent_id,
								ack):

		self.pack_set_camera_resolution_cnt+=1
		if self.pack_set_camera_resolution_cnt >255:
			self.pack_set_camera_resolution_cnt = 0

		payload = bytearray(pack("<B",
								ack))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_RESPONSE,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_SET_CAMERA_RESOLUTION_ID,
							self.pack_set_camera_resolution_cnt, 
							payload)
		return final_packet, length

	pack_set_rtk_correction_base_cnt = 0
	def pack_set_rtk_correction_base_pkt(self,
								comonpent_id,
								ack):

		self.pack_set_rtk_correction_base_cnt+=1
		if self.pack_set_rtk_correction_base_cnt >255:
			self.pack_set_rtk_correction_base_cnt = 0

		payload = bytearray(pack("<B",
								ack))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_RESPONSE,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_SET_RTK_CORRECTION_BASE_ID,
							self.pack_set_rtk_correction_base_cnt, 
							payload)
		return final_packet, length

	pack_set_audio_control_cnt = 0
	def pack_set_audio_control_pkt(self,
								comonpent_id,
								ack):

		self.pack_set_audio_control_cnt+=1
		if self.pack_set_audio_control_cnt >255:
			self.pack_set_audio_control_cnt = 0

		payload = bytearray(pack("<B",
								ack))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_RESPONSE,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_SET_AUDIO_CONTROL_ID,
							self.pack_set_audio_control_cnt, 
							payload)
		return final_packet, length


	ext_logger_status_cnt = 0
	def pack_logger_status(self,
							comonpent_id,
							device_id,
							size,
							section_num,
							usage_percentage
							):
		self.ext_logger_status_cnt+=1
		if self.ext_logger_status_cnt >255:
			self.ext_logger_status_cnt = 0
		

		payload = bytearray(pack("<BIHH",
								comonpent_id,
								size,
								section_num,
								usage_percentage))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_lOGGER_STATUS_ID,
							self.ext_logger_status_cnt, 
							payload)
		return final_packet, length

	logger_info_cmd_cnt = 0
	def pack_logger_info_cmd(self,
								comonpent_id,
								section_number,
								trigger
								):


		self.logger_info_cmd_cnt+=1
		if self.logger_info_cmd_cnt >255:
			self.logger_info_cmd_cnt = 0
		

		payload = bytearray(pack("<IB",
								section_number,
								trigger))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_CMD_LOGGER_INFO_ID,
							self.logger_info_cmd_cnt, 
							payload)
		return final_packet, length

	ext_flash_erase_cnt = 0
	def pack_ext_flash_erase_cmd(self,
								comonpent_id,
								device_id
								):


		self.ext_flash_erase_cnt+=1
		if self.ext_flash_erase_cnt >255:
			self.ext_flash_erase_cnt = 0
		

		payload = bytearray(pack("<BBBB",
								device_id,
								device_id,
								device_id,
								device_id))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_CMD_EXT_FLASH_ERASE_ID,
							self.ext_flash_erase_cnt, 
							payload)
		return final_packet, length

	pack_cmd_request_fc_ver_and_id_cnt = 0
	def pack_cmd_request_fc_ver_and_id(self, comonpent_id,type ):
		self.pack_cmd_request_fc_ver_and_id_cnt+=1
		if self.pack_cmd_request_fc_ver_and_id_cnt >255:
			self.pack_cmd_request_fc_ver_and_id_cnt = 0
			

		payload = bytearray(pack("<I", type))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_CMD_REQUEST_FC_VER_AND_ID,
							self.pack_cmd_request_fc_ver_and_id_cnt, 
							payload)
		return final_packet, length

	pack_firmware_update_request_cnt = 0
	def pack_firmware_update_request(self,comonpent_id,key):

		self.pack_firmware_update_request_cnt+=1
		if self.pack_firmware_update_request_cnt >255:
			self.pack_firmware_update_request_cnt = 0
			

		payload = bytearray(pack("<I",key))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_REQ_FW_UPDATE_ID,
							self.pack_firmware_update_request_cnt, 
							payload)
		return final_packet, length


	pack_reset_waypoint_cnt = 0
	def pack_reset_waypoint(self):
		self.pack_reset_waypoint_cnt+=1
		if self.pack_reset_waypoint_cnt >255:
			self.pack_reset_waypoint_cnt = 0
		payload = bytearray(pack("<B", 0x00))
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							AVILINK_COMPONENT_ID_APP, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_WAYPOINT_RESET_ID,
							self.pack_reset_waypoint_cnt, 
							payload)
		return final_packet, length		

	pack_trigger_waypoint_cnt = 0
	def pack_trigger_waypoint(self,comonpent_id,list_size):
		self.pack_trigger_waypoint_cnt+=1
		if self.pack_trigger_waypoint_cnt >255:
			self.pack_trigger_waypoint_cnt = 0
		payload = bytearray(pack("<ffhhB",10,4,2,list_size,0))
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_WAYPOINT_TRIGGER,
							self.pack_trigger_waypoint_cnt, 
							payload)
		return final_packet, length

	pack_upload_waypoint_cnt = 0
	def pack_upload_waypoint(self,comonpent_id,start_index,waypoints):
		self.pack_upload_waypoint_cnt+=1
		if self.pack_upload_waypoint_cnt >255:
			self.pack_upload_waypoint_cnt = 0
		final_payload = bytes([])
		print("start index : ",start_index)
		for i in range (0,10):
			if(start_index+i > len(waypoints)):
				_lat = 0
				_lon = 0
				
				_height = 20
				_tol_radius = 0
				_tol_height = 0
			
				_flight_speed = 0
				_ascend_speed = 0
				
				_descent_speed = 0
				_heading = 0
				
				_loiter_time = 0
				_reserved1 = 0
				_reserved2 = 0
				_mission_type = 0
				_param0 = 0
				_param1 = 0
				_param2 = 0
				_param3 = 0
				_param4 = 0
				_param5 = 0
				_param6 = 0
				_param7 = 0
				_param8 = 0
				_param9 = 0
			else:	
				waypoint = waypoints[start_index+i-1]
							
				_lat = int(waypoint.lat * 10000000)
				_lon = int(waypoint.lon * 10000000)
				# if (start_index+i) == 1: 
				# 	_height = waypoint.first_point_height
				# 	print(waypoint.first_point_height)
				# else :	
				# 	_height = waypoint.flight_height
				_height = waypoint.flight_height
				_tol_radius = waypoint.tol_radius
				_tol_height = waypoint.tol_alt
			
				_flight_speed = waypoint.flight_speed
				_ascend_speed = waypoint.ascend_speed
				
				_descent_speed = waypoint.descent_speed
				_heading = waypoint.heading
				
				# if(start_index+i == len(waypoints)): 
				# 	_loiter_time = 5
				# else:
				# 	_loiter_time = waypoint.loiter_time	
				_loiter_time = waypoint.loiter_time	
				_reserved1 = waypoint.reserved1
				_reserved2 = waypoint.reserved2
				# if(start_index+i == len(waypoints)): 
				# 	_mission_type = 2
				# else :
				# 	_mission_type = waypoint.mission_type
				_mission_type = waypoint.mission_type
				_param0 = waypoint.param0
				_param1 = waypoint.param1
				_param2 = waypoint.param2
				_param3 = waypoint.param3
				_param4 = waypoint.param4
				_param5 = waypoint.param5
				_param6 = waypoint.param6
				_param7 = waypoint.param7
				_param8 = waypoint.param8
				_param9 = waypoint.param9
			
			payload = bytearray(pack(
			"<hiiffffffhhiiBiiffffhhBB",
			start_index,
			_lon,
			_lat,
			_height,
			_tol_radius,
			_tol_height,
			_flight_speed,
			_ascend_speed,
			_descent_speed,
			_heading,
			_loiter_time,
			_reserved1,
			_reserved2,
			_mission_type,
			_param0,
			_param1,
			_param2,
			_param3,
			_param4,
			_param5,
			_param6,
			_param7,
			_param8,
			_param9))
			final_payload = concat(final_payload,payload)
			
	

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(final_payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_WAYPOINT_UPLOAD,
							self.pack_upload_waypoint_cnt, 
							final_payload)

		return final_packet, length	

	pack_set_parameter_cnt = 0
	def pack_set_parameter(self,_value,_id,_type):
		self.pack_set_parameter_cnt+=1
		if self.pack_set_parameter_cnt >255:
			self.pack_set_parameter_cnt = 0
	
		payload = pack("<fhb",_value,_id,_type.value)
		
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							AVILINK_COMPONENT_ID_APP, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_SET_PARAMETER_ID,
							self.pack_set_parameter_cnt, 
							payload)
		return final_packet, length



	pack_mission_control_cnt = 0
	def pack_mission_control(self,target,control):
		self.pack_mission_control_cnt+=1
		if self.pack_mission_control_cnt >255:
			self.pack_mission_control_cnt = 0
	
		payload = pack("<hb",target,control)
		
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							AVILINK_COMPONENT_ID_APP, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_MISSION_CONTROL_ID,
							self.pack_mission_control_cnt, 
							payload)
		return final_packet, length
	

# typedef enum {
# 	TAP_TO_GO_STATUS_STOP = 0,
# 	TAP_TO_GO_STATUS_TRACKING,
# 	TAP_TO_GO_STATUS_CHANGE_POS,
# 	TAP_TO_GO_STATUS_CHANGE_HEADING,
# 	TAP_TO_GO_STATUS_CHANGE_HEIGHT,
# 	TAP_TO_GO_STATUS_CHANGE_SPEED,
# 	TAP_TO_GO_STATUS_ARRIVED,
# } TAP_TO_GO_STATE;
	pack_tap_to_go_set_point_cnt = 0
	def pack_tap_to_go_set_point(self, lat, lon, heading, height, speed, state, reserved1, reserved2):
		self.pack_tap_to_go_set_point_cnt+=1
		if self.pack_tap_to_go_set_point_cnt >255:
			self.pack_tap_to_go_set_point_cnt = 0
	
		payload = pack("<iifffBII", lat, lon, heading, height, speed, state, reserved1, reserved2)
		
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							AVILINK_COMPONENT_ID_APP, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_TAP_TO_GO_SET_POINT_ID,
							self.pack_tap_to_go_set_point_cnt, 
							payload)
		return final_packet, length

	pack_set_flight_mode_cnt = 0
	def pack_set_flight_mode(self,flight_mode,teaching):
		self.pack_set_flight_mode_cnt+=1
		if self.pack_set_flight_mode_cnt >255:
			self.pack_set_flight_mode_cnt = 0
	
		payload = pack("<BBBB",flight_mode,teaching,0,0)
		
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							AVILINK_COMPONENT_ID_APP, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_SET_FLIGHT_MODE_ID,
							self.pack_set_flight_mode_cnt, 
							payload)
		return final_packet, length

	pack_takeoff_landing_control_cnt = 0
	def pack_takeoff_landing_control(self,takeoffHeight, triggerType,reserved1,reserve2):
		self.pack_takeoff_landing_control_cnt+=1
		if self.pack_takeoff_landing_control_cnt >255:
			self.pack_takeoff_landing_control_cnt = 0
	
		payload = pack("<fBBB",takeoffHeight,triggerType,reserved1,reserve2)
		
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							AVILINK_COMPONENT_ID_APP, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_TAKEOFF_LANDING_CONTROL_ID,
							self.pack_takeoff_landing_control_cnt, 
							payload)
		return final_packet, length

	pack_save_to_rom_cnt = 0
	def pack_save_to_rom(self):
		self.pack_save_to_rom_cnt+=1
		if self.pack_save_to_rom_cnt >255:
			self.pack_save_to_rom_cnt = 0
	
		payload = pack("<b",1)
		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							AVILINK_COMPONENT_ID_APP, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_SAVE_TO_ROM,
							self.pack_save_to_rom_cnt, 
							payload)
		return final_packet, length						


	def decode_gps_status(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<IiifIBB",packet.payload)

	def decode_attitude_data(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<fff",packet.payload)

	def decode_heartbeat(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<IHBB",packet.payload)

	def decode_ping_latency(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<B",packet.payload)

	def decode_computer_module_control(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<BBBBBBBB",packet.payload)
	
	def decode_set_camera_resolution(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<BBBB",packet.payload)

	def decode_set_audio_control(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return packet

	def decode_set_rtk_correction_base(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return packet

	def decode_bc_logger_section_lines_data(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<HffffffffffffffffffffffffffffffffffffffffffffffffffH",packet.payload)

	def decode_logger_status(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<BIHH",packet.payload)

	def decode_fc_log(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<Ifffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",packet.payload)

	def decode_resp_request_fc_ver_and_id(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		print("pkt len:",packet.length)
		return unpack("<B40s40s22s8s",packet.payload)

	def decode_firmware_update_request(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<I",packet.payload)

	def decode_response_firmware_status(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		print("p:", binascii.hexlify(packet.payload))
		return unpack("<II392s",packet.payload)

	def decode_firmware_transfer_init(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		
		return unpack("<II",packet.payload)
	
	
	def decode_firmware_transfer_payload(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")

		return unpack("<I2048s")

	def decode_resp_param(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<IHBB",packet.payload)

	def decode_shutter_control(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<BBIIiifffIBffII",packet.payload)

	def decode_resp_waypoint_reset(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		print("pkt len:",packet.length)
		return unpack("<B",packet.payload)

	def decode_resp_waypoint_trigger(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		print("pkt len:",packet.length)
		return unpack("<B",packet.payload)

	def decode_resp_waypoint_upload(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<hB",packet.payload)
	def decode_resp_set_parameter(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<B",packet.payload)	

	def decode_drone_status_api(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack('<IIIBBBiiffffffffffBIBffffHHffBBBBHHHHHHHHfhfffff',packet.payload)

	def decode_external_module_control(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack('<BIIIhhhBBB',packet.payload)


class WaypointContent:
    def __init__(self, lat: float, lon: float, **kwargs):
        self.lat = lat
        self.lon = lon
        self.vertex_size = kwargs.get('vertex_size',0)
        self.flight_height = kwargs.get('flight_height',20)
        self.first_point_height = kwargs.get('first_point_height',23.0)
        self.flight_speed = kwargs.get('flight_speed',4.0)
        self.tol_radius = kwargs.get('tol_radius', 1.0)
        self.tol_alt = kwargs.get('tol_alt',1.0)
        self.ascend_speed = kwargs.get('ascend_speed',1.5)
        self.descent_speed = kwargs.get('descent_speed',1.5)
        self.heading = kwargs.get('heading',-1)
        self.loiter_time = kwargs.get('loiter_time',0)
        self.reserved1 = kwargs.get('reserved1',0)
        self.reserved2 = kwargs.get('reserved2',0)
        self.mission_type = kwargs.get('mission_type',0)
        self.param0 = kwargs.get('param0',0)
        self.param1 = kwargs.get('param1',0)
        self.param2 = kwargs.get('param2',0.0)
        self.param3 = kwargs.get('param3',0.0)
        self.param4 = kwargs.get('param4',0.0)
        self.param5 = kwargs.get('param5',0.0)
        self.param6 = kwargs.get('param6',0)
        self.param7 = kwargs.get('param7',0)
        self.param8 = kwargs.get('param8',0)
        self.param9 = kwargs.get('param9',0)				

def create_waypoints(data):
    waypoints = []
    mission_latlon = data.get('mission_latlon', [])
    
    # Common parameters to share among waypoints
    common_params = {key: data[key] for key in data if key not in ['mission_latlon']}
    
    for lat, lon in mission_latlon:
        waypoints.append(WaypointContent(lat, lon, **common_params))
    
    return waypoints
					
def concat(*arrays):
    # Determine the total length of the result array
    total_length = sum(len(array) for array in arrays)

    # Create the result array
    result = bytearray(total_length)

    # Copy the source arrays into the result array
    current_index = 0
    for array in arrays:
        result[current_index:current_index + len(array)] = array
        current_index += len(array)

    return bytes(result)  # Convert back to immutable bytes

