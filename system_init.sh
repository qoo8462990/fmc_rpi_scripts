workspace=/home/avilon/fmc_rpi_scripts

cd $workspace

source ./service/stop_all_services.sh

sudo .pyenv/bin/python fmu_init.py

source ./service/deploy.sh