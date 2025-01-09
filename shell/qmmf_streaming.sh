#!/bin/bash

# if [ -f "/home/avilon/multi_vio_v2_ws/run_camera_app.sh" ]; then
#     echo "Use camera app ros node."
#     source /home/avilon/multi_vio_v2_ws/run_camera_app.sh
# else
    # if ping -q -c 1 -W 1 www.google.com >/dev/null; then
        # echo "IPv4 is up"
        # sleep 1
        /home/avilon/camera-app/cmd/rb5/rb5 -config /home/avilon/camera-app/cmd/rb5/config_cam1.yaml
    # else
    #     echo "IPv4 is down"
    # fi
# fi
