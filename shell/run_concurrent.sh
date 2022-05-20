if ping -q -c 1 -W 1 8.8.8.8 >/dev/null; then
    echo "IPv4 is up"
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python3 /home/avilon/fmc_rpi_scripts/mqtt_avicon_server.py &
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python3 /home/avilon/fmc_rpi_scripts/serial_port_server.py &
else
    echo "IPv4 is down"
fi

