# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"
    sleep 1
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/upgrade.py
# else
#     echo "IPv4 is down"
# fi


