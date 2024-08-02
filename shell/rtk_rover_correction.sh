# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"
    sleep 1
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python3 /home/avilon/fmc_rpi_scripts/rtk_correction/rtk_rover_correction.py
# else
#     echo "IPv4 is down"
# fi


