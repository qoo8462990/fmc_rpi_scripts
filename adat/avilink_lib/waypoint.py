
import serial
import os
import time

import avilink_lib.avilink

avi = avilink_lib.avilink.Monitor()
packet = avilink_lib.avilink.AviLinkPacket()

class WaypointContent:
    def __init__(self, lat: float, lon: float, **kwargs):
        self.lat = lat
        self.lon = lon
        self.vertex_size = kwargs.get('vertex_size', 0)
        self.flight_height = kwargs.get('flight_height', 20)
        self.first_point_height = kwargs.get('first_point_height', 23.0)
        self.flight_speed = kwargs.get('flight_speed', 4.0)
        self.tol_radius = kwargs.get('tol_radius', 1.0)
        self.tol_alt = kwargs.get('tol_alt', 1.0)
        self.ascend_speed = kwargs.get('ascend_speed', 1.5)
        self.descent_speed = kwargs.get('descent_speed', 1.5)
        self.heading = kwargs.get('heading', -1)
        self.loiter_time = kwargs.get('loiter_time', 0)
        self.reserved1 = kwargs.get('reserved1', 0)
        self.reserved2 = kwargs.get('reserved2', 0)
        self.mission_type = kwargs.get('mission_type', 0)
        self.param0 = kwargs.get('param0', 0)
        self.param1 = kwargs.get('param1', 0)
        self.param2 = kwargs.get('param2', 0.0)
        self.param3 = kwargs.get('param3', 0.0)
        self.param4 = kwargs.get('param4', 0.0)
        self.param5 = kwargs.get('param5', 0.0)
        self.param6 = kwargs.get('param6', 0)
        self.param7 = kwargs.get('param7', 0)
        self.param8 = kwargs.get('param8', 0)
        self.param9 = kwargs.get('param9', 0)

def upload_waypoint(ser, waypoints):
          os.system('sudo systemctl stop mqtt_avicon.service')
          time.sleep(0.5)
          # with serial.Serial(port_value, 460800) as ser:
          #    ser.timeout = 0
          #    # set return height
          #    send_buff,length = avi.pack_set_parameter(waypoints[0].first_point_height,419,avilink_lib.avilink.VariableType.FLOAT)
          #    ser.write(send_buff)
          #    print("send avilink_set_parameter")
          # time.sleep(0.2)
          # with serial.Serial(port_value, 460800) as ser:
          ser.timeout = 0     
          # reset mission (clear mission list)
          send_buff,length = avi.pack_reset_waypoint()
          print(send_buff,length)
          ser.write(send_buff)
          start_time = time.time()
          got_response = False
          print("send avilink_waypoint_reset")
          while not got_response:
               bs = ser.read(ser.in_waiting)
               for b in bs:
                    if avi.decode(packet,b):
                         if packet.op == avilink_lib.avilink.AVILINK_OPERATION_RESPONSE:
                              if packet.id == avilink_lib.avilink.AVILINK_WAYPOINT_RESET_ID:
                                   ack = avi.decode_resp_waypoint_reset(packet) 
                                   print("reset ack:",ack[0])              
                                   got_response =True
               if (time.time() - start_time) > 0.1:
                    ser.write(send_buff)
                    start_time = time.time()
                    print("resend reset payload")


          send_buff,length = avi.pack_trigger_waypoint(avilink_lib.avilink.AVILINK_COMPONENT_ID_APP,len(waypoints))
          ser.write(send_buff)
          start_time = time.time()
          got_response = False
          print("send avilink_waypoint_trigger")
          while not got_response:
               bs = ser.read(ser.in_waiting)
               for b in bs:
                    if avi.decode(packet,b):
                         if packet.op == avilink_lib.avilink.AVILINK_OPERATION_RESPONSE:
                              if packet.id == avilink_lib.avilink.AVILINK_WAYPOINT_TRIGGER:
                                   ack = avi.decode_resp_waypoint_trigger(packet) 
                                   print("trigger ack:",ack[0])            
                                   got_response =True
                                   if ack[0] == 0:
                                        return False
                                   elif ack[0] == 1:
                                        print("trigger successful")   
               if (time.time() - start_time) > 10:
                    ser.write(send_buff)
                    start_time = time.time()
                    print("resend trigger payload")

          start_index = 1
          send_buff,length = avi.pack_upload_waypoint(avilink_lib.avilink.AVILINK_COMPONENT_ID_APP,start_index,waypoints)
          ser.write(send_buff)
          start_time = time.time()
          
          finish = False
          print("send avilink_waypoint_upload")
          while not finish:
               bs = ser.read(ser.in_waiting)
               for b in bs:
                    if avi.decode(packet,b):
                         if packet.op == avilink_lib.avilink.AVILINK_OPERATION_RESPONSE:
                              if packet.id == avilink_lib.avilink.AVILINK_WAYPOINT_UPLOAD:
                                   next_target_index,ack = avi.decode_resp_waypoint_upload(packet) 
                                   print("upload next_target_index:",next_target_index)
                                   print("upload ack:",ack)           
                                   if ack == 0:
                                        os.system('sudo systemctl start mqtt_avicon.service')
                                        return False
                                   elif ack == 1:
                                        send_buff,length = avi.pack_upload_waypoint(avilink_lib.avilink.AVILINK_COMPONENT_ID_APP,next_target_index,waypoints)
                                        ser.write(send_buff)
                                   elif ack == 2:
                                        os.system('sudo systemctl start mqtt_avicon.service')
                                        print("upload successful")
                                        return True
                                   elif ack == 3:
                                        ser.write(send_buff)
                                        start_time = time.time()

               if (time.time() - start_time) > 3:
                    ser.write(send_buff)
                    start_time = time.time()
                    print("resend upload payload")   
                    os.system('sudo systemctl start mqtt_avicon.service')   
                    return False       

          os.system('sudo systemctl start mqtt_avicon.service')
          return False   