#!/bin/bash

# Set the new value for the 'type' key
new_type_value=$1

# Specify the path to your YAML file
yaml_file="/home/avilon/fmu-core/cmd/rb5/config.yaml"


# Check that new_type_value is "wwan" AND interface wwan0 exists
if [ "$new_type_value" = "wwan" ] && ip link show wwan0 >/dev/null 2>&1; then
    echo "Change to WWAN in next bootup"
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/fmu_init_no_request.py -i wwan
    sync
elif [ "$new_type_value" == "wifi" ]; then
    echo "Change to WIFI in next bootup"
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/fmu_init_no_request.py -i wifi
    sync
elif [ "$new_type_value" == "p2p" ] && ip link show usb0 >/dev/null 2>&1; then
    echo "Change to P2P in next bootup"
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/fmu_init_no_request.py -i p2p
    sync
else
    echo "Invalid new_type_value. Exiting..."
    exit 1
fi

