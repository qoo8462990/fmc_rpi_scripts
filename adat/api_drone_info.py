import paho.mqtt.client as mqtt
import time
import binascii
import urllib.request
import json
import random
import avilink_lib.avilink
import avilink_lib.waypoint
import serial
import ssl
import yaml
import configparser
import api_mission as api_mission
import api_message
import adat_json
from datetime import datetime
import fcntl
import array
import os
import sys
import threading
import tempfile
from collections import deque
import subprocess
#sdcard protection buffer
_sd_buffer = deque(maxlen=1000)  # tune size for your RAM
# export PYTHONIOENCODING=utf-8
uav_info = json.loads(adat_json.adat_uav_info)

# --------------------------------------------------------------------- sdcard
# /sdcard is owned by the sdcard.mount systemd unit (service/sdcard.mount).
# This process must never mount it directly: a bare mount(8) creates a mount
# systemd does not know about, so the unit state and the real mount table
# diverge and the device-unit binding can no longer tear the mount down on
# removal -- which is the stale-mount bug sdcard.mount exists to prevent.
# Recovery is therefore a request to the owner, not a mount of our own.
SDCARD_MOUNT = "/sdcard"
SDCARD_DEVICE = "/dev/mmcblk0p1"
SDCARD_UNIT = "sdcard.mount"
SD_RECOVER_INTERVAL = 30   # seconds between recovery requests

_sd_last_recover = 0.0


def _unescape(field):
    """Decode the octal escapes the kernel writes into /proc/self/mounts."""
    for code, char in (('\\040', ' '), ('\\011', '\t'), ('\\012', '\n'), ('\\134', '\\')):
        field = field.replace(code, char)
    return field


def _mount_entry(path):
    """Return (device, fstype) for the filesystem mounted exactly at path, or None."""
    entry = None
    try:
        with open("/proc/self/mounts") as f:
            for line in f:
                parts = line.split()
                # compare the mount point field only; a prefix or substring match
                # also hits the device column and points such as /sdcard_backup
                if len(parts) >= 3 and _unescape(parts[1]) == path:
                    entry = (_unescape(parts[0]), parts[2])  # last match wins if stacked
    except OSError:
        return None
    return entry


def sdcard_state(path=SDCARD_MOUNT):
    """'ok'     - mounted and responding
    'stale'  - still in the mount table but the card is gone. The kernel does not
               unmount on a hot removal, so os.path.ismount() keeps returning True
               while every write fails EIO -- that check cannot be trusted here.
    'absent' - not mounted
    """
    entry = _mount_entry(path)
    if entry is None:
        return 'absent'
    device = entry[0]
    if device.startswith('/dev/') and not os.path.exists(device):
        return 'stale'
    try:
        os.statvfs(path)
    except OSError:
        return 'stale'
    return 'ok'


def request_sdcard_mount(state=None):
    """Ask systemd to (re)mount the card. Rate limited; returns True if usable after.

    `systemctl restart` on a stale mount is safe because sdcard.mount carries
    LazyUnmount=yes, so the detach succeeds even while other processes still hold
    the dead filesystem open.
    """
    global _sd_last_recover
    if state is None:
        state = sdcard_state()
    if state == 'ok':
        return True

    now = time.time()
    if now - _sd_last_recover < SD_RECOVER_INTERVAL:
        return False
    _sd_last_recover = now

    if state == 'absent' and not os.path.exists(SDCARD_DEVICE):
        return False  # no card in the slot; nothing for systemd to mount

    action = "restart" if state == 'stale' else "start"
    try:
        subprocess.check_call(["systemctl", action, SDCARD_UNIT],
                              stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        print(f"Asked systemd to {action} {SDCARD_UNIT}")
    except (subprocess.CalledProcessError, OSError) as e:
        print(f"Could not {action} {SDCARD_UNIT}: {e}")
        return False
    return sdcard_state() == 'ok'


def is_sdcard_mounted(path=SDCARD_MOUNT):
    """True only if the card is mounted AND responding (a stale mount is not)."""
    return sdcard_state(path) == 'ok'
def safe_write_to_file(data, filepath):
    try:
        # Check if SD card is mounted
        sdcard_root = os.path.dirname(filepath).split('/')[1]
        mount_point = "/" + sdcard_root
        if not is_sdcard_mounted(mount_point):
            print(f"Error: {mount_point} is not mounted")
            return False
        # Ensure directory exists. Never create the mount point itself: while the
        # card is absent that writes onto the eMMC underneath it, where the files
        # are hidden the moment the card arrives and silently consume rootfs.
        parent = os.path.dirname(filepath)
        if os.path.abspath(parent) != os.path.abspath(mount_point):
            os.makedirs(parent, exist_ok=True)
        # Write directly to file (append JSON line)
        with open(filepath, 'a+') as f:
            json.dump(data, f)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        return True
    except OSError as e:
        print(f"Error writing to file: {str(e)}")
        return False
    except Exception as e:
        print(f"Unexpected error while writing: {str(e)}")
        return False
def _is_path_on_a_mounted_fs(path=SDCARD_MOUNT):
    """True if path is itself an active, responding mount point.

    The old prefix match accepted an unrelated mount whose point was a prefix of
    path, and accepted a stale mount whose card had already been pulled.
    """
    return sdcard_state(os.path.abspath(path)) == 'ok'
def _append_json_line(data, dest_path):
    """
    Append one JSON object as a line, then fsync so it survives a card removal.

    This used to write a temp file and os.replace() it over dest_path, which
    TRUNCATED the log to a single line on every call -- the opposite of the
    append the callers expect. Line-at-a-time append is the correct primitive
    for a rolling log; a rename only makes sense for whole-file state.
    """
    with open(dest_path, "a") as f:
        json.dump(data, f)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
def safe_write_to_sdcard_line_json(data, filepath="/sdcard/drone_api.json"):
    """
    If /sdcard is mounted, ensure subdir exists and append atomically.
    If not mounted, buffer to RAM; caller can call flush_sd_buffer() later.
    Returns True if written or buffered successfully, False on hard error.
    """
    sd_root = "/sdcard"
    if _is_path_on_a_mounted_fs(sd_root):
        try:
            # make subdirs only (NOT the mount point)
            parent = os.path.dirname(filepath)
            if os.path.abspath(parent) != os.path.abspath(sd_root):
                os.makedirs(parent, exist_ok=True)
            _append_json_line(data, filepath)  # one JSON object per line
            return True
        except OSError as e:
            # If I/O error (card yanked mid-write), fall back to buffer
            print(f"SD write error, buffering: {e}")
            _sd_buffer.append((time.time(), filepath, data))
            return True
    else:
        # Not mounted—buffer to RAM to avoid touching /sdcard
        _sd_buffer.append((time.time(), filepath, data))
        return True
def flush_sd_buffer():
    """Try to flush any buffered lines to /sdcard when it's mounted."""
    sd_root = "/sdcard"
    if not _is_path_on_a_mounted_fs(sd_root):
        return 0
    flushed = 0
    remaining = deque()
    while _sd_buffer:
        ts, fp, data = _sd_buffer.popleft()
        try:
            parent = os.path.dirname(fp)
            if os.path.abspath(parent) != os.path.abspath(sd_root):
                os.makedirs(parent, exist_ok=True)
            _append_json_line(data, fp)
            flushed += 1
        except Exception as e:
            # Keep it for next time
            print(f"Flush failed, will retry later: {e}")
            remaining.append((ts, fp, data))
            # brief backoff: avoid tight loops if card flips state
            break
    _sd_buffer.extendleft(reversed(remaining))
    return flushed
def api_mission_decoder(payload):
    task = api_mission.decode_api_json(payload)
    if task == "Auto_Start":
        print('Auto_Start')
        uav_info["navigation"]["flight_mode"] = "Auto_Start"
        uav_info["status"] = "OnGoing"
    elif task == "process_stop":
        print('process_stop')
        uav_info["navigation"]["flight_mode"] = "process_stop"
        uav_info["status"] = "OnGoing"
    elif task == "process":
        print('process')
        uav_info["navigation"]["flight_mode"] = "process"
        uav_info["status"] = "OnGoing"
        data = json.loads(payload)
        step = data.get("step", "")
        uav_info["step"] = step
        print(step)
    elif task == "auto_RTL":
        print('auto_RTL')
        uav_info["navigation"]["flight_mode"] = "auto_RTL"
        uav_info["status"] = "OnGoing"
    elif task == "arming":
        print('arming')
        uav_info["navigation"]["flight_mode"] = "Auto_Start"
        uav_info["status"] = "OnGoing"
    elif task == "takeoff":
        print('takeoff')
        uav_info["navigation"]["flight_mode"] = "Auto_Start"
        uav_info["status"] = "OnGoing"
    else :
        print('Wrong Task')
# avilon borker MQTT interupt
def on_subscribe_mq_avilon(client, userdata, mid, granted_qos):
    print("🍏 mq_avilon subcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')    
def on_message_mq_avilon(client1, userdata, message):

	if message.topic == "Security/mqtt_server/"+device_name+"/avilink/data/telemetry/api/mission":
		print(  message.topic, message.payload)
		task = api_mission.decode_api_json(message.payload)
		if task == "Auto_Start":
			print('Auto_Start')
			uav_info["navigation"]["flight_mode"] = "Auto_Start"
			uav_info["status"] = "OnGoing"
		elif task == "process_stop":
			print('process_stop')
			uav_info["navigation"]["flight_mode"] = "process_stop"
			uav_info["status"] = "OnGoing"
		elif task == "process":
			print('process')
			uav_info["navigation"]["flight_mode"] = "process"
			uav_info["status"] = "OnGoing"
		elif task == "auto_RTL":
			print('auto_RTL')
			uav_info["navigation"]["flight_mode"] = "auto_RTL"
			uav_info["status"] = "OnGoing"
		elif task == "arming":
			print('arming')
			uav_info["navigation"]["flight_mode"] = "Auto_Start"
			uav_info["status"] = "OnGoing"
		elif task == "takeoff":
			print('takeoff')
			uav_info["navigation"]["flight_mode"] = "Auto_Start"
			uav_info["status"] = "OnGoing"
		else :
			print('Wrong Task')
	elif message.topic == "Security/"+device_name+"/mqtt_server/avilink/fmu_resp/internet_status":
		# print( 'internet_status: ', message.topic, message.payload)

		at_command = str(message.payload, encoding = "utf-8")
		at_command_info = at_command.split(":")
		if at_command_info[0] == '+QENG':
			# +QENG: "servingcell",
			# <state>,<sysmode>,<submode>,
			# <MCC>,<MNC>,<cellid>,<pcid>,<earfcn>,
			# <freq_band_ind>,<ul_bandwidth>,<dl_bandwidth>,<tac>,
			# <RSRP>,<RSRQ>,<RSSI>,<SINR>,<CQI>
			parser = at_command_info[1].split(",")
			TAC = parser[12]
			RSRP = parser[13]
			RSRQ = parser[14]
			RSSI = parser[15]
			SINR = parser[16]
			CQI = parser[17]
			uav_info["communication"]["rsrp"] = RSRP
			uav_info["communication"]["rsrq"] = RSRQ
			uav_info["communication"]["rssi"] = RSSI
			uav_info["communication"]["sinr"] = SINR
			print(uav_info["communication"])
			
def on_connect_mq_avilon(client, userdata, flags, rc):
	# print(rc)
	if rc == 0:
		print("🍏 connected mq_avilon ok")
	else:
		print("🍏 connected mq_avilon fail")

# Orin borker MQTT interupt
def on_subscribe_mq_orin(client, userdata, mid, granted_qos):
    print("🍓 mq_orin subcribe : ", client,userdata,mid,granted_qos)
    # os.system('sudo systemctl start webrtc_streaming.service')    
def on_message_mq_orin(client1, userdata, message):
	# print(  message.topic, message.payload)
	
	if message.topic == "ai/target":
		task = api_mission.decode_api_json(message.payload)
		if task == "Auto_Start":
			print('Auto_Start')
			uav_info["navigation"]["flight_mode"] = "Auto_Start"
			uav_info["status"] = "OnGoing"
		elif task == "process_stop":
			print('process_stop')
			uav_info["navigation"]["flight_mode"] = "process_stop"
			uav_info["status"] = "OnGoing"
		elif task == "process":
			print('process')
			uav_info["navigation"]["flight_mode"] = "process"
			uav_info["status"] = "OnGoing"

			data = json.loads(message.payload)
			step = data.get("step", "")
			uav_info["step"] = step
			print(step)

		elif task == "auto_RTL":
			print('auto_RTL')
			uav_info["navigation"]["flight_mode"] = "auto_RTL"
			uav_info["status"] = "OnGoing"
		elif task == "arming":
			print('arming')
			uav_info["navigation"]["flight_mode"] = "Auto_Start"
			uav_info["status"] = "OnGoing"
		elif task == "takeoff":
			print('takeoff')
			uav_info["navigation"]["flight_mode"] = "Auto_Start"
			uav_info["status"] = "OnGoing"
		else :
			print('Wrong Task')

	elif message.topic == "ai/message":
		msg = api_message.decode_api_json(message.payload)
		# publish customer message to avilon MQTT broker
		ret = client_mq_avilon.publish(topic="Security/"+device_name+"/mqtt_server/avilink/data/telemetry/api/message", payload=json.dumps(uav_info), qos=0, retain=False)



	
	
def on_connect_mq_orin(client, userdata, flags, rc):
	# print(rc)
	if rc == 0:
		print("🍓 connected mq_orin ok")
		client.subscribe("ai/#")
	else:
		print("🍓 connected mq_orin fail")


# avilon server MQTT declaration
# Load the YAML file
with open('/home/avilon/fmu-core/cmd/rb5/config.yaml', 'r') as file:
	data = yaml.safe_load(file)


device_name = 'avicon'+data['fc_info']['displayserial36']
base36pw = data['fc_info']['coreserial36']
broker_address = data['mqtt']['host']
port = data['mqtt']['port']
print("🍏 avilon_server_mqtt:", device_name, base36pw, broker_address, port)


client_mq_avilon = mqtt.Client(device_name+"api")
client_mq_avilon.username_pw_set(username=device_name,password=base36pw)
client_mq_avilon.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
# client1.tls_set(ca_certs='./droxo_local.crt')
# client1.tls_set(ca_certs='./yi_rog_server.crt')
client_mq_avilon.tls_insecure_set(True)

client_mq_avilon.on_message = on_message_mq_avilon
client_mq_avilon.on_connect = on_connect_mq_avilon
client_mq_avilon.on_subscribe = on_subscribe_mq_avilon

try:
    client_mq_avilon.connect(broker_address, int(port), keepalive=5) #connect to broker
except:
    time.sleep(1)
    print('🍏 mq_avilon connection failed')


client_mq_avilon.subscribe("Security/mqtt_server/"+device_name+"/avilink/data/telemetry/api/#")
client_mq_avilon.subscribe("Security/"+device_name+"/mqtt_server/avilink/fmu_resp/internet_status/#")
# client_mq_avilon.subscribe("Security/landing_platform")
# client_mq_avilon.subscribe("Security/system_info/time/#")
# client_mq_avilon.subscribe("rtk/#")
client_mq_avilon.loop_start()


# Orin Mqtt server 
orin_username = 'avilon'                  # wait for broker
orin_pw = 'avilon'                        # wait for broker
orin_broker_address = '192.168.144.100' # wait for broker
orin_port = 1883                        # wait for broker
print("🍓 orin_server_mqtt:", orin_username, orin_pw, orin_broker_address, orin_port)


client_mq_orin = mqtt.Client(orin_username+"api")
# client_mq_orin.username_pw_set(username=orin_username,password=orin_pw)
# client_mq_orin.tls_set("/usr/lib/ssl/certs/ca-certificates.crt")
# client_mq_orin.tls_insecure_set(True)

client_mq_orin.on_message = on_message_mq_orin
client_mq_orin.on_connect = on_connect_mq_orin
client_mq_orin.on_subscribe = on_subscribe_mq_orin

try:
    client_mq_orin.connect(orin_broker_address, int(orin_port), keepalive=5) #connect to broker
except:
    time.sleep(1)
    print('🍓 mq_orin connection failed')
    os.execv(sys.executable, [sys.executable] + sys.argv)


client_mq_orin.loop_start()


# enable avilink
print('Start Decode avilink')
avi = avilink_lib.avilink.Monitor() 
packet = avilink_lib.avilink.AviLinkPacket()
idx = 0
ser_port = "/dev/FT_PORTA"
with serial.Serial(ser_port, 921600) as ser:

    if ser_port == "/dev/ttyHS1":
        fd = ser.fileno()  # raw file-descriptor

        # 2. Prepare a writable 4-byte buffer
        status_buf = array.array('i', [0])   # signed 32-bit int on every glibc arch

        # 3. Issue the ioctl.  mutate_flag=True makes ioctl() write back into the buffer.
        TIOCPMGET = 0x544D                    # power-management (PM) status query
        fcntl.ioctl(fd, TIOCPMGET, status_buf, True)

        # 4. Read the result exactly as you would in C.
        status = status_buf[0]
        print(f"driver PM status = 0x{status:08X}")
        start_time = time.time()
        packet_count = 0

        print("Starting packet monitoring...")
        print("Press Ctrl+C to stop and see final report")


    while True:
        bs = ser.read(ser.in_waiting)
        # bs = ser.readline()
        # rx_byte = int.from_bytes(ser.read(), byteorder='little', signed=False)
        # rx_buffer.append(rx_byte);
        for b in bs:
            if avi.decode(packet, b) == True:

                if packet.op ==  avilink_lib.avilink.AVILINK_OPERATION_COMMAND:
                    if packet.id ==  avilink_lib.avilink.AVILINK_EXTERNAL_MODULE_CONTROL_ID:
                        module_name, param1, param2, param3, param4, param5, param6, param7, param8, param9 = avi.decode_external_module_control(packet)
                        # adat orin gimbal control
                        # param1 Reserved
                        # param2 Reserved
                        # param3 Reserved
                        # param4 gimbal yaw angel   none -1000
                        # param5 gimbal pitch angel none -1000
                        # param6 gimbal roll angel  none -1000
                        # param7 kim status none = 0, ready = 1, spray = 2, stop = 3
                        # param8 Reserved
                        # param9 Reserved
                        print(module_name, param1, param2, param3, param4, param5, param6, param7, param8, param9)
                        if param7 == 3:
                            print("gimbal reset")
                            cmd = json.loads(adat_json.adat_gimbal_reset)
                            cmd["timestamp"] = param3
                            _payload_send = json.dumps(cmd)
                            ret = client_mq_orin.publish(topic="uav/control", payload=_payload_send, qos=0, retain=False)
                        elif param7 == 4:
                            print("gimbal mapping")
                            cmd = json.loads(adat_json.adat_gimbal_mapping)
                            cmd["timestamp"] = param3
                            _payload_send = json.dumps(cmd)
                            ret = client_mq_orin.publish(topic="uav/control", payload=_payload_send, qos=0, retain=False)
                        elif param7 == 1:
                            print("kim manual mode")
                            cmd = json.loads(adat_json.adat_kim_manual_mode)
                            cmd["timestamp"] = param3
                            _payload_send = json.dumps(cmd)
                            ret = client_mq_orin.publish(topic="uav/control", payload=_payload_send, qos=0, retain=False)
                        elif param7 == 2:
                            print("kim spray mode")
                            cmd = json.loads(adat_json.adat_kim_spray)
                            cmd["timestamp"] = param3
                            _payload_send = json.dumps(cmd)
                            ret = client_mq_orin.publish(topic="uav/control", payload=_payload_send, qos=0, retain=False)

                elif packet.op ==  avilink_lib.avilink.AVILINK_OPERATION_BROADCAST:
                    if packet.id ==  avilink_lib.avilink.AVILINK_DRONE_STATUS_API_ID:
                        sys_time, flight_time, unix_time, fc_mode, api_mode, error_state, lat, lon, alt, x, y, z, hs, vs, vvel, roll, pitch, yaw, numsv, pacc, fix_type, hmsl, battery_percentage, vbatt, ibatt, wp_tracking_index, total_wp, wp_h_dist, wp_v_dist, wp_run_state, api_mission_status, rssi, rsrp, m1, m2, m3, m4, m5, m6, m7, m8, temp_fc, temp_telem,reserve1, reserve2,reserve3,reserved4,reserved5 = avi.decode_drone_status_api(packet)
                        
                        idx = idx+1
                        uav_info["timestamp"] = unix_time
                        uav_info["index"] = idx

                        # typedef enum {
                        #         FC_RateMode = 0,
                        #         FC_RateSafeMode,
                        #         FC_AttitudeMode,
                        #         FC_AltitudeMode,
                        #         FC_GPSRateMode,
                        #         FC_GPSWaypointMode,
                        #         FC_GPSPOIMode,
                        #         FC_GPSWP_ABMode,
                        #         FC_GoHomeMode,
                        #         FC_SmartGoHomeMode,
                        #         FC_FailSafeMode,
                        #         FC_SettingMode,
                        #         FC_CalibrationMode,
                        #         FC_TakeoffMode,
                        #         FC_LandingMode,
                        #         FC_GPSTapToGoMode,
                        #         FC_VisionAiding,
                        #         FC_VisionTapToGoMode,
                        #         FC_AutoResume,
                        #         FC_PrecisionManualGPS,
                        #         FC_CNCInspect,
                        #         FC_SentryMode,
                        #         FC_VisionOFMode
                        # }FCFlightMode;
                        uav_info["navigation"]["fc_flight_mode"] = fc_mode
                        # uav_info["navigation"]["flight_mode"] = api_mode
                        # if fc_mode == 5:
                        #     uav_info["flight_mode"] = "Auto_Start"
                        # elif fc_mode == 14:
                        #     uav_info["flight_mode"] = "auto_RTL"
                        #     uav_info["status"] = "OnGoing"
                        # elif fc_mode == 15:
                        #     uav_info["flight_mode"] = "process"
                        #     if api_mission_status == 0:
                        #         uav_info["flight_mode"] = "process_stop"



                        uav_info["navigation"]["global_position"]["lat"] = lat*0.0000001
                        uav_info["navigation"]["global_position"]["lon"] = lon*0.0000001
                        uav_info["navigation"]["global_position"]["alt"] = alt

                        uav_info["navigation"]["local_position"]["x"] = x
                        uav_info["navigation"]["local_position"]["y"] = y
                        uav_info["navigation"]["local_position"]["z"] = z

                        uav_info["navigation"]["velocity"]["horizontal"] = vvel
                        uav_info["navigation"]["velocity"]["vertical"] =  vs

                        uav_info["sensors"]["gps"]["satellites"] =  numsv
                        uav_info["sensors"]["gps"]["snr"] =  -1
                        uav_info["sensors"]["gps"]["fix_type"] =  fix_type

                        uav_info["sensors"]["imu"]["roll"] =  roll
                        uav_info["sensors"]["imu"]["pitch"] =  pitch
                        uav_info["sensors"]["imu"]["yaw"] =  yaw

                        uav_info["power"]["battery"]["percentage"] =  battery_percentage
                        uav_info["power"]["battery"]["voltage"] =  vbatt
                        uav_info["power"]["battery"]["current"] =  ibatt
                        uav_info["power"]["battery"]["temperature"] =  -1

                        uav_info["mission"]["current_waypoint"] =  wp_tracking_index
                        uav_info["mission"]["total_waypoints"] =  total_wp
                        uav_info["mission"]["remaining_distance"] =  wp_h_dist

                        # uav_info["communication"]["rssi"] = rssi
                        # uav_info["communication"]["rsrp"] = -1

                        uav_info["other"]["pacc"] = pacc
                        uav_info["other"]["numsv"] = numsv
                        uav_info["other"]["msl"] = hmsl
                        uav_info["other"]["m1"] = m1
                        uav_info["other"]["m2"] = m2
                        uav_info["other"]["m3"] = m3
                        uav_info["other"]["m4"] = m4
                        uav_info["other"]["m5"] = m5
                        uav_info["other"]["m6"] = m6
                        uav_info["other"]["vvel"] = vvel
                        uav_info["other"]["temperature_fc"] = temp_fc
                        uav_info["other"]["temperature_telem"] = temp_telem

                        
                        # typedef enum {
                        # 	WP_V2_STATUS_WAITING = 0,
                        # 	WP_V2_STATUS_PENDING,
                        # 	WP_V2_STATUS_ACTIVE,
                        # 	WP_V2_STATUS_TRACKING,
                        # 	WP_V2_STATUS_MISSION,
                        # 	WP_V2_STATUS_REACH_TARGET,	
                        # 	WP_V2_STATUS_DO_FUNCTION,
                        # 	WP_V2_STATUS_DONE,
                        # 	WP_V2_STATUS_ERROR,
                        # 	WP_V2_STATUS_OBSTACLE_DETECTED
                        # } WP_V2_RUN_STATUS;

                        # typedef enum {
                        # 	TAP_TO_GO_STATUS_STOP = 0,
                        # 	TAP_TO_GO_STATUS_TRACKING,
                        # 	TAP_TO_GO_STATUS_CHANGE_POS,
                        # 	TAP_TO_GO_STATUS_CHANGE_HEADING,
                        # 	TAP_TO_GO_STATUS_CHANGE_HEIGHT,
                        # 	TAP_TO_GO_STATUS_CHANGE_SPEED,
                        # 	TAP_TO_GO_STATUS_ARRIVED,
                        # } TAP_TO_GO_STATE;
                        uav_info["mission_status"] = wp_run_state
                        if fc_mode == 5 and wp_run_state == 7:
                            uav_info["status"] = "Complete"
                        if fc_mode == 15 and wp_run_state == 6:
                            uav_info["status"] = "Complete"
                        if api_mission_status == 1:
                            uav_info["status"] = "Complete"
                            uav_info["step"] = "000"


                        # print(json.dumps(uav_info))
                        # print(sys_time,lat,lon,alt)
                        # print(uav_info["navigation"]["global_position"]["lat"],uav_info["navigation"]["global_position"]["lon"])
                        _payload_send = json.dumps(uav_info)
                        # Publish to MQTT
                        ret = client_mq_orin.publish(topic="uav/info", payload=_payload_send, qos=0, retain=False)
                        
                        # Save to file with error handling.
                        # os.path.ismount() was the check here, and it lies after a
                        # hot removal -- the kernel leaves the mount in place, so it
                        # returned True while every write failed EIO. sdcard_state()
                        # distinguishes a stale mount from a live one.
                        filepath = "/sdcard/drone_api.json"
                        _sd_state = sdcard_state()
                        if _sd_state == 'ok':
                            if not safe_write_to_file(uav_info, filepath):
                                # the card can drop between the check and the write
                                request_sdcard_mount()
                        else:
                            # Rate limited internally, so this is cheap to call from
                            # the telemetry loop; it no-ops when there is no card.
                            if not request_sdcard_mount(_sd_state):
                                print(f"SD card not available ({_sd_state}), skipping write")


