#!/bin/bash

# Read the configuration file
CONFIG_FILE="/home/avilon/fmc_rpi_scripts/rtk_correction/rtk_config"
IFS=$'\n' read -d '' -r -a lines < $CONFIG_FILE

# Extract the parameters from the configuration file
latitude=${lines[0]}
longitude=${lines[1]}
username=${lines[2]}
password=${lines[3]}
caster=${lines[4]}
port=${lines[5]}
mountpoint=${lines[6]}

# Construct and run the command
/home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/rtk_correction/ntrip_client.py -u "$username" -p "$password" -m 100000 -r 100 -v -2 "$caster" "$port" "$mountpoint" -y /dev/FT_PORTB
