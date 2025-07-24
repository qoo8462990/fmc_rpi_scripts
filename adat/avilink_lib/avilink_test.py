import avilink
import binascii
import crcmod
from struct import *
if __name__ == '__main__':
	
	print(avilink.AVILINK_HEADER.to_bytes(1,byteorder='little', signed=False))
	a = avilink.Monitor() 
	packet = avilink.AviLinkPacket()
	final_buff =[]
	send_buff, length = a.pack_heartbeat(0x01, 0x12, 0,  0, 0x01) 
	final_buff+=send_buff
	print("full_packet:", binascii.hexlify(send_buff), "len:", len(send_buff) )
	send_buff, length = a.pack_heartbeat(0x01, 0x12, 0,  0, 0x01) 
	final_buff+=send_buff
	print("full_packet:", binascii.hexlify(send_buff), "len:", len(send_buff)  )

	send_buff, length = a.pack_heartbeat(0x01, 0x12, 0,  0, 0x01) 
	final_buff+=send_buff
	print("full_packet:", binascii.hexlify(send_buff), "len:", len(send_buff)  )

	# for b in send_buff:
	# 	a.decode(packet,b)



	send_buff, length = a.pack_attitude_data(avilink.AVILINK_COMPONENT_ID_AVICON, 20.0,10.5,30.4)
	final_buff+=send_buff
	print("full_packet:", binascii.hexlify(send_buff), "len:", len(send_buff)  )
	#ack_gps_status(self,comonpent_id,itow,lat,lon,alt,pacc,fix_type,numsv)
	send_buff, length = a.pack_gps_status(avilink.AVILINK_COMPONENT_ID_AVICON, 100000,230177930,1202086810,5,100,2,16)
	final_buff+=send_buff

	send_buff, length = a.pack_firmware_update_request(avilink.AVILINK_COMPONENT_ID_APP, 80000)
	final_buff+=send_buff
	for b in final_buff:
		
		if a.decode(packet, b) == True:
			print(packet)
			if packet.id == avilink.AVILINK_LINK_ATTITUDE_DATA_ID:

				roll,pitch,yaw = a.decode_attitude_data(packet)
				print("roll:", roll, "pitch:",pitch, "yaw:",yaw)
				print("get AVILINK_LINK_ATTITUDE_DATA_ID")

			elif packet.id == avilink.AVILINK_HEARTBEAT_ID:
				system_time,error,state,uav_type = a.decode_heartbeat(packet)
				print("get AVILINK_HEARTBEAT_ID")
				print("system_time:",system_time,"error:",hex(error),"state",state,"uav_type",uav_type);

			elif packet.id == avilink.AVILINK_LINK_GPS_STATUS_ID:
				# lat,lon,alt,pacc,fix_type,numsv= unpack("<IIfIBB",packet.payload)
				itow,lat,lon,alt,pacc,fix_type,numsv = a.decode_gps_status(packet)
				print("get AVILINK_GPS_STATUS_ID")
				print("lat:",lat,"lon:",lon,"alt",alt,"fix_type",fix_type);	
			elif packet.id == avilink.AVILINK_REQ_FW_UPDATE_ID:
				# lat,lon,alt,pacc,fix_type,numsv= unpack("<IIfIBB",packet.payload)
				passkey = a.decode_firmware_update_request(packet)
				print("get AVILINK_REQ_FW_UPDATE_ID")
				print("passkey:",passkey)