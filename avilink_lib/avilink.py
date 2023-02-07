import binascii
import crcmod
from struct import *
import attr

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
AVILINK_COMPONENT_ID_Vision_Module = 0x06

AVILINK_HEARTBEAT_PKT_LEN = 8
AVILINK_ATTITUDE_DATA_LEN = 12

AVILINK_HEARTBEAT_PKT_ID = 1
AVILINK_LINK_ATTITUDE_DATA_ID = 4
AVILINK_LINK_GPS_STATUS_ID = 5
AVILINK_EXTENDED_INFORMATION_ID = 40
AVILINK_SCALED_PRESSURE_ID = 41
AVILINK_REQ_FW_UPDATE_LEN = 4
AVILINK_REQ_FW_UPDATE_ID = 6
AVILINK_RES_FW_UPDATE_ID = 7
AVILINK_REQ_FW_TRANSFER_INIT_ID = 7
AVILINK_REQ_FW_TRANSFER_PAYLOAD_ID = 8
AVILINK_REQ_PARAMETER_ID = 1
AVILINK_CMD_REQUEST_FC_VER_AND_ID = 28
AVILINK_RESP_REQUEST_FC_VER_AND_ID = 28
@attr.s
class AviLinkPacket:
	crc32 = attr.ib(type=int, default =0)
	start = attr.ib(type=int, default =0)
	op= attr.ib(type=int, default =0)
	length= attr.ib(type=int, default =0)
	sender_id= attr.ib(type=int, default =0)
	receiver_id= attr.ib(type=int, default =0)
	id= attr.ib(type=int, default =0)
	payload = attr.ib(type=bytearray, default =0)

	# def set(self, crc32, start,op, length, sender_id, sender_id, receiver_id, packet_id, payload):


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
				print("len:", self.payload_length)

		elif self.parser_state == AVILINK_PARSE_STATE_GOT_LENGTH_HIGH_BYTE:

			if verbose == 1:
				print("AVILINK_PARSE_STATE_GOT_LENGTH_HIGH_BYTE")

			if (self.payload_length == 0):
				print("length is zero")
				self.parser_state = AVILINK_PARSE_STATE_IDLE
				self.idx =0
				self.buffer.clear()
			elif self.payload_length <= 2048:
				self.buffer.append(b)
				self.idx = self.idx + 1
			elif (self.payload_length > 2048) :
				self.parser_state = AVILINK_PARSE_STATE_IDLE
				self.idx =0
				self.buffer.clear()
				print("length is more than 2048")

			if self.idx == (AVILINK_HEADER_LEN + AVILINK_CRC32_LEN + self.payload_length):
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
					print("crc error, , payload:",binascii.hexlify(self.buffer))
					
					self.parser_state = AVILINK_PARSE_STATE_IDLE
					self.idx =0
					self.buffer.clear()


			elif (self.idx >	(AVILINK_HEADER_LEN + AVILINK_CRC32_LEN + self.payload_length) ) or  (self.idx>2048):
				print("error: length too long, payload:",binascii.hexlify(self.buffer))

				self.parser_state = AVILINK_PARSE_STATE_IDLE
				self.idx =0	
				self.buffer.clear()
				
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
	def pack_gps_status(self,comonpent_id,itow,lat,lon,alt,pacc,fix_type,numsv):

# 		int32_t	lat
# int32_t	lon
# float	alt
# int32_t	pAcc
# uint8_t	fix_type
# uint8_t	numsv
		self.pack_gps_status_cnt+=1
		if self.pack_gps_status_cnt >255:
			self.pack_gps_status_cnt = 0


		payload = bytearray(pack("<IiifIBB",itow,lat,lon,alt,pacc,fix_type,numsv))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_LINK_GPS_STATUS_ID,
							self.pack_gps_status_cnt, 
							payload)
		return final_packet, length
	pack_extended_information_cnt = 0
	def pack_extended_information(self,comonpent_id, extended_state, reserved, temp):

		self.pack_extended_information_cnt+=1
		if self.pack_extended_information_cnt >255:
			self.pack_extended_information_cnt = 0
			

		payload = bytearray(pack("<IIh",extended_state,reserved,temp))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_EXTENDED_INFORMATION_ID,
							self.pack_extended_information_cnt, 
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

	pack_response_firmware_status_cnt = 0
	def pack_response_firmware_status(self, comonpent_id, response_status, seq_id):

		self.pack_response_firmware_status_cnt+=1
		if self.pack_response_firmware_status_cnt >255:
			self.pack_response_firmware_status_cnt = 0
			

		payload = bytearray(pack("<II",response_status, seq_id))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_RESPONSE,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_RES_FW_UPDATE_ID,
							self.pack_response_firmware_status_cnt, 
							payload)
		return final_packet, length	
	pack_firmware_transfer_init_cnt = 0
	def pack_firmware_transfer_init(self, comonpent_id, size, crc32):

		self.pack_firmware_transfer_init_cnt+=1
		if self.pack_firmware_transfer_init_cnt >255:
			self.pack_firmware_transfer_init_cnt = 0
			

		payload = bytearray(pack("<II",size,crc32))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_REQ_FW_TRANSFER_INIT_ID,
							self.pack_firmware_transfer_init_cnt, 
							payload)
		return final_packet, length
	
	pack_firmware_transfer_payload_cnt = 0
	def pack_firmware_transfer_payload(self, comonpent_id, seq_id, _payload):

		self.pack_firmware_transfer_payload_cnt+=1
		if self.pack_firmware_transfer_payload_cnt >255:
			self.pack_firmware_transfer_payload_cnt = 0
			

		payload = bytearray(pack("<I2048s",seq_id,_payload))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_REQ_FW_TRANSFER_PAYLOAD_ID,
							self.pack_firmware_transfer_payload_cnt, 
							payload)
		return final_packet, length


	# uint16_t param_id;

	pack_request_param_cnt = 0
	def pack_request_param(self, comonpent_id,param_id ):
		self.pack_request_param_cnt+=1
		if self.pack_request_param_cnt >255:
			self.pack_request_param_cnt = 0
			

		payload = bytearray(pack("<H", param_id))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_COMMAND,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_AVICON, 
							AVILINK_REQ_PARAMETER_ID,
							self.pack_request_param_cnt, 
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

	def decode_extended_information(self, packet):
		# if isinstance(packet.AviLinkPacket) is not True:
		# 	print("wrong type")
		return unpack("<IIh", packet.payload)
	
	def decode_scaled_pressure(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
	# 		uint32_t system_time;//ms from boot up
	# int32_t press;
	# int32_t temp;
		return unpack("<Iii",packet.payload)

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

	def decode_resp_request_fc_ver_and_id(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		print("pkt len:",packet.length)
		return unpack("<B40s40s22s8s",packet.payload)