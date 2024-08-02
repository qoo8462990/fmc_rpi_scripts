workspace=/home/avilon/fmc_rpi_scripts

cd $workspace

source ./service/stop_all_services.sh

chmod +x ./shell/dial.sh         
chmod +x ./shell/qmmf_streaming.sh  
chmod +x ./shell/qmmf_streaming_camera_2.sh  
chmod +x ./shell/v4l2_streaming.sh
chmod +x ./shell/fmu_control.sh  
chmod +x ./shell/run_concurrent.sh
chmod +x ./shell/ifttt_line_publish.sh
chmod +x ./shell/upgrade.sh
chmod +x ./shell/rtk_rover_correction.sh
chmod +x ./shell/fmu_internet_setup.sh
chmod +x ./shell/wifi_ap.sh

chmod +x ./service/deploy.sh
chmod +x ./service/show_status.sh
chmod +x ./service/stop_all_services.sh

# sudo .pyenv/bin/python fmu_init.py