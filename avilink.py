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
AVILINK_COMPONENT_ID_IMU_CALIBRATOR = 0x06
AVILINK_COMPONENT_ID_AVICON_COMPUTER = 0x07
AVILINK_COMPONENT_ID_AVISION = 0x08
AVILINK_COMPONENT_ID_RTK_STATION = 0x09

AVILINK_HEARTBEAT_PKT_LEN = 8
AVILINK_ATTITUDE_DATA_LEN = 12

AVILINK_HEARTBEAT_PKT_ID = 1
AVILINK_LINK_ATTITUDE_DATA_ID = 4
AVILINK_LINK_GPS_STATUS_ID = 5
AVILINK_EXTENDED_INFORMATION_ID = 40
AVILINK_SCALED_PRESSURE_ID = 41
AVILINK_LANDING_PLATFORM_GPS_PKT_ID = 25
AVILINK_LANDING_PLATFORM_MAG_PKT_ID = 30
AVILINK_LOCAL_NED_VELOCITY_ID =15
AVILINK_BATTERY_STATUS_ID = 18
AVILINK_INTERNET_STATUS_ID = 35
AVILINK_RTK_EXT_INFO_ID = 45
AVILINK_BATTERY_STATUS_EXT_ID = 46
AVILINK_FLIGHT_MODE_RateMode 		= 0
AVILINK_FLIGHT_MODE_RateSafeMode	= 1
AVILINK_FLIGHT_MODE_AttitudeMode=2
AVILINK_FLIGHT_MODE_AltitudeMode=3
AVILINK_FLIGHT_MODE_GPSRateMode=4
AVILINK_FLIGHT_MODE_GPSWaypointMode=5
AVILINK_FLIGHT_MODE_GPSPOIMode=6
AVILINK_FLIGHT_MODE_GPSWP_ABMode=7
AVILINK_FLIGHT_MODE_GoHomeMode=8
AVILINK_FLIGHT_MODE_SmartGoHomeMode=9
AVILINK_FLIGHT_MODE_FailSafeMode=10
AVILINK_FLIGHT_MODE_SettingMode=11
AVILINK_FLIGHT_MODE_CalibrationMode=12
AVILINK_FLIGHT_MODE_TakeoffMode=13
AVILINK_FLIGHT_MODE_LandingMode=14
AVILINK_FLIGHT_MODE_GPSTapToGoMode=15
AVILINK_LINK_BC_TIMES_ID=44
AVILINK_LINK_BC_RC_CHANNEL_DATA_ID=16
AVILINK_LINK_BC_FC_LOG_ID=39
AVILINK_HUMIDITY_TEMPERATURE_SENSOR_ID = 55
AVILINK_LINK_INS_FULL_SOLUTION_ID = 53
AVILINK_ACTUATOR_OUTPUT_ID = 31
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
			elif self.payload_length <= 4096:
				self.buffer.append(b)
				self.idx = self.idx + 1
			elif (self.payload_length > 4096) :
				self.parser_state = AVILINK_PARSE_STATE_IDLE
				self.idx =0
				self.buffer.clear()
				print("length is more than 512")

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
					# print("crc error, , payload:",binascii.hexlify(self.buffer))
					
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

		# print("heartbeat cnt",self.pack_heartbeat_cnt)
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
	def pack_extended_information(self,comonpent_id, extended_state, rev1,rev2,rev3,rev4, temp):

		self.pack_extended_information_cnt+=1
		if self.pack_extended_information_cnt >255:
			self.pack_extended_information_cnt = 0
			

		payload = bytearray(pack("<Ibbbbh",extended_state, rev1,rev2,rev3,rev4,temp))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_EXTENDED_INFORMATION_ID,
							self.pack_extended_information_cnt, 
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
		return unpack("<Ibbbbh", packet.payload)
	
	def decode_scaled_pressure(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
	# 		uint32_t system_time;//ms from boot up
	# int32_t press;
	# int32_t temp;
		return unpack("<Iii",packet.payload)

	def decode_internet_status(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<IBBBH",packet.payload)

	def decode_rtk_ext_info(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<IiiIIIIIiiiHHHHBBBB",packet.payload)



	def pack_landing_platform_gps_pkt(self,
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
							AVILINK_LANDING_PLATFORM_GPS_PKT_ID,
							self.pack_gps_raw_cnt, 
							payload)
		return final_packet, length
	pack_mag_raw_cnt = 0
	def pack_landing_platform_mag_pkt(self,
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
							AVILINK_LANDING_PLATFORM_MAG_PKT_ID,
							self.pack_mag_raw_cnt, 
							payload)
		return final_packet, length

	def decode_landing_platform_gps_status(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<IiiiIiiiIIBB",packet.payload)
	
	def decode_landing_platform_mag_status(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<fhhh",packet.payload)
	def decode_local_ned_velocity(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<ffff",packet.payload)
	pack_local_ned_velocity_pkt_cnt = 0
	def pack_local_ned_velocity_pkt(self,
								comonpent_id,
								vx,
								vy,
								vz,
								hvel):
		self.pack_local_ned_velocity_pkt_cnt+=1
		if self.pack_local_ned_velocity_pkt_cnt >255:
			self.pack_local_ned_velocity_pkt_cnt = 0

	# 		float x;
	# float y;
	# float z;
	# float vel;

		payload = bytearray(pack("<ffff",
								vx,
								vy,
								vz,
								hvel))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_LOCAL_NED_VELOCITY_ID,
							self.pack_local_ned_velocity_pkt_cnt, 
							payload)
		return final_packet, length

	def decode_battery_status(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<fffH",packet.payload)

	pack_battery_status_pkt_cnt = 0
	def pack_battery_status_pkt(self,
								comonpent_id,
								v_batt,
								i_batt,
								i_dc_motor,
								pcu_error_state):
		self.pack_battery_status_pkt_cnt+=1
		if self.pack_battery_status_pkt_cnt >255:
			self.pack_battery_status_pkt_cnt = 0

    # float v_batt;
    # float i_batt;
    # float i_dc_motor;
    # uint16_t pcu_error_state;
		payload = bytearray(pack("<fffH",
								v_batt,
								i_batt,
								i_dc_motor,
								pcu_error_state))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_BATTERY_STATUS_ID,
							self.pack_battery_status_pkt_cnt, 
							payload)
		return final_packet, length

	def decode_battery_status_extend(self, packet):
		# float v_batt;
	    # float i_batt;
	    # float i_dc_motor;

	    # uint32_t q_batt;
	    # uint16_t pcu_error_state;
	    # uint16_t reserved1;
	    # uint16_t reserved2;
	    # uint16_t reserved3;
	    # uint16_t reserved4;
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<fffIHHHHH",packet.payload)
	def decode_fc_log(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
	# 	uint8_t device_id;
	# uint32_t size;
	# uint16_t section_num;
	# uint16_t usage_percentage;
		return unpack("<IIffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",packet.payload)

	pack_humidity_temperature_sensor_cnt = 0
	def pack_humidity_temperature_sensor_pkt(self,
								comonpent_id,
								sys_time,
								temperature,
								humidity_percent):

		self.pack_humidity_temperature_sensor_cnt+=1
		if self.pack_humidity_temperature_sensor_cnt >255:
			self.pack_humidity_temperature_sensor_cnt = 0

		payload = bytearray(pack("<Ihh",sys_time,temperature,humidity_percent))

		final_packet, length = self.finalize_packet(AVILINK_OPERATION_BROADCAST,
							len(payload), 
							comonpent_id, 
							AVILINK_COMPONENT_ID_NONE, 
							AVILINK_HUMIDITY_TEMPERATURE_SENSOR_ID,
							self.pack_humidity_temperature_sensor_cnt, 
							payload)
		return final_packet, length
		
	def decode_times_pkt(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<IIIII",packet.payload)
		
	def decode_rc_channel_data_pkt(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<ffffffffffffffffffffB",packet.payload)

	def decode_humidity_temperature_sensor_pkt(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<Ihh",packet.payload)

	def decode_ins_full_solution_pkt(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		#	uint16_t	utc_year;
		#	uint8_t		utc_month;
		#	uint8_t		utc_day;
		#	uint8_t		utc_hour;
		#	uint8_t		utc_min;
		#	uint8_t		utc_sec;
		#	uint32_t    utc_nano;
		#	float       ned_pos_x;
		#	float       ned_pos_y;
		#	float       ned_pos_z;
		#	float       ned_vel_x;
		#	float       ned_vel_y;
		#	float       ned_vel_z;
		#	float       ned_acc_x;
		#	float       ned_acc_y;
		#	float       ned_acc_z;
		#	float       roll;
		#	float       pitch;
		#	float       yaw;
		#	uint32_t    gnss_pos_acc;
		#	uint8_t     gnss_fix_state;
		#	double      gnss_lat;
		#	double      gnss_lon;
		#	double      gnss_msl;
		#	float       acc_x;
		#	float       acc_y;
		#	float       acc_z;
		#	float       gyro_x;
		#	float       gyro_y;
		#	float       gyro_z;
		#	int32_t     baro_p;
		#	int32_t     baro_t;
		#	int16_t     mag_x;
		#	int16_t     mag_y;
		#	int16_t     mag_z;
		return unpack("<HBBBBBIffffffffffffIBdddffffffiihhh",packet.payload)
	def decode_actuator_output_pkt(self, packet):
		if isinstance(packet,AviLinkPacket) is not True:
			print("wrong type!")
		return unpack("<HHHHHHHH",packet.payload)
	#define LINK_ACTUATOR_OUTPUT_LEN 16
#define LINK_ACTUATOR_OUTPUT_ID 31

# typedef struct _link_actuator_output_t{
#     uint16_t m1;
#     uint16_t m2;
#     uint16_t m3;
#     uint16_t m4;
#     uint16_t m5;
#     uint16_t m6;
#     uint16_t m7;
#     uint16_t m8;
# }link_actuator_output_t;