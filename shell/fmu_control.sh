# DEPRECATED (2026-07-30): runs fmu_control.py, which is deprecated and not deployed.
# Reached only via fmu_control.service, itself commented out of service/deploy.sh.
# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"
    sleep 1
    /home/avilon/fmc_rpi_scripts/.pyenv/bin/python3 /home/avilon/fmc_rpi_scripts/fmu_control.py
# else
    # echo "IPv4 is down"
# fi


