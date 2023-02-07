

## Build

```
adb shell

cd /home/avilon/fmc_rpi_script
make

cd shell

chmod +x /home/avilon/fmc_rpi_scripts/shell/dial.sh         
chmod +x /home/avilon/fmc_rpi_scripts/shell/qmmf_streaming.sh  
chmod +x /home/avilon/fmc_rpi_scripts/shell/v4l2_streaming.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/fmu_control.sh  
chmod +x /home/avilon/fmc_rpi_scripts/shell/run_concurrent.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/ifttt_line_publish.sh

chmod +x /home/avilon/fmc_rpi_scripts/service/deploy.sh
chmod +x /home/avilon/fmc_rpi_scripts/service/show_status.sh
chmod +x /home/avilon/fmc_rpi_scripts/service/stop_all_services.sh
```




## Run Manually
Need 2 terminal and run at the same time
```
// Terminal 1
.pyenv/bin/python ./serial_port_server.py 
// Terminal 2
.pyenv/bin/python ./mqtt_avicon_server.py 
```


## Deploy (run automatically)
Need 2 terminal and run at the same time
```
cd /home/avilon/fmc_rpi_script/service
./deploy.sh


// stop service
./stop_all_services.sh
// show status
./show_status.sh
```


## Upgrade avicon manually
Need 2 terminal and run at the same time
```
cd /home/avilon/fmc_rpi_script/
make

-t -> which ttyUSB is telemtry
-f -> upgrade filename, please check with app upgrade list

/home/avilon/fmc_rpi_scripts/.pyenv/bin/python /home/avilon/fmc_rpi_scripts/upgrade.py -t ttyUSB0 -f example.bin
