#!/bin/bash

# Set the new value for the 'type' key
new_type_value=$1

# Specify the path to your YAML file
yaml_file="/home/avilon/fmu-core/cmd/rb5/config.yaml"


if [ "$new_type_value" == "wwan" ]; then
    echo "Change to WWAN in next bootup"
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/fmu_init_no_request.py -i wwan
elif [ "$new_type_value" == "wifi" ]; then
    echo "Change to WIFI in next bootup"
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/fmu_init_no_request.py -i wifi
elif [ "$new_type_value" == "p2p" ]; then
    echo "Change to P2P in next bootup"
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/fmu_init_no_request.py -i p2p
else
    echo "Invalid new_type_value. Exiting..."
    exit 1
fi

