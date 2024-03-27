
# /home/avilon/perf_RBSDK.sh perf

# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"
    # systemctl stop qmmf_streaming.service
    # systemctl stop v4l2_streaming.service
    systemctl stop fmu_control.service

    systemctl restart upgrade.service
    # /home/avilon/fmc_rpi_scripts/.pyenv/bin/python3 /home/avilon/fmc_rpi_scripts/mqtt_avicon_server.py &
    # /home/avilon/fmc_rpi_scripts/.pyenv/bin/python3 /home/avilon/fmc_rpi_scripts/serial_port_server.py &

    /home/avilon/fmu-core/cmd/rb5/rb5 -config /home/avilon/fmu-core/cmd/rb5/config.yaml
# else
#     echo "IPv4 is down"
# fi

