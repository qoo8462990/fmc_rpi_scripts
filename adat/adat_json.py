import json

adat_uav_info = '''
{
  "timestamp": 0,
  "index": 0,
  "navigation": {
    "fc_flight_mode": 0,
    "flight_mode": "Auto_Start",
    "global_position": {
      "lat": 23.123456,
      "lon": 120.987654,
      "alt": 120.3,
      "datum": "WGS84"
    },
    "local_position": {
      "x": 20.5,
      "y": 30.1,
      "alt": 120.3
    },
    "velocity": {
      "horizontal": 8.2,
      "vertical": 0.5,
      "unit": "m/s"
    }
  },
  "sensors": {
    "gps": {
      "satellites": 16,
      "snr": 45,
      "fix_type": 0
    },
    "imu": {
      "roll": -0.3,
      "pitch": 1.2,
      "yaw": 45.7,
      "unit": "degrees"
    }
  },
  "power": {
    "battery": {
      "percentage": 78,
      "voltage": 24.7,
      "current": 10,
      "temperature": 23,
      "unit": {
        "voltage": "V",
        "current": "A",
        "temperature": "°C"
      }
    }
  },
  "mission": {
    "current_waypoint": 5,
    "total_waypoints": 12,
    "remaining_distance": 850.3,
    "unit": "meters"
  },
  "communication": {
    "rssi": 0,
    "rsrp": 0,
    "rsrq": 0,
    "sinr": 0,
    "downlink": {
      "latency": 28,
      "quality": 97,
      "unit": {
        "rssi": "db",
        "rsrp": "db",
        "latency": "ms",
        "quality": "% QoS"
      }
    }
  },
  "other": {
    "pacc": 50,
    "numsv": 30,
    "msl": 57.4,
    "m1": 10,
    "m2": 10,
    "m3": 10,
    "m4": 10,
    "m5": 10,
    "m6": 10,
    "vvel": 4.2,
    "temperature_fc": 45.5,
    "temperature_telem": 60.2,
    "unit": {
      "m1~m6": "ms2",
      "temperature_fc": "°C",
      "temperature_telem": "°C",
      "latency": "ms",
      "quality": "% QoS"
    }
  },
  "errors": [
    {
      "code": "0x3012",
      "description": "ESC_OVERHEAT",
      "severity": "CRITICAL"
    }
  ],
  "status": "Idel",
  "mission_status": 0,
  "step": "000"
}
'''


adat_gimbal_reset = '''
{
    "timestamp": 1715749001.500, 
    "task": “EO_Center"
}
'''

adat_gimbal_mapping = '''
{
    "timestamp": 1715749001.500, 
    "task": Vertical_View"
}
'''

adat_kim_manual_mode= '''
{
    "timestamp": 1715749001.500, 
    "task": manual_mode"
}
'''

adat_kim_spray= '''
{
    "timestamp": 1715749001.500, 
    "task": spray"
}
'''