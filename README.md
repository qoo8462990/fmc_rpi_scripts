

## Build
```
adb shell

cd /home/avilon/fmc_rpi_script
make
```
Add scripts permission
```
chmod +x /home/avilon/fmc_rpi_scripts/shell/dial.sh         
chmod +x /home/avilon/fmc_rpi_scripts/shell/qmmf_streaming.sh  
chmod +x /home/avilon/fmc_rpi_scripts/shell/qmmf_streaming_camera_2.sh  
chmod +x /home/avilon/fmc_rpi_scripts/shell/v4l2_streaming.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/fmu_control.sh  
chmod +x /home/avilon/fmc_rpi_scripts/shell/run_concurrent.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/ifttt_line_publish.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/upgrade.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/rtk_rover_correction.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/fmu_internet_setup.sh
chmod +x /home/avilon/fmc_rpi_scripts/shell/wifi_ap.sh

chmod +x /home/avilon/fmc_rpi_scripts/service/deploy.sh
chmod +x /home/avilon/fmc_rpi_scripts/service/show_status.sh
chmod +x /home/avilon/fmc_rpi_scripts/service/stop_all_services.sh
```
## Initialized
Run with no arguments and it asks for the deployment shape:
```
.pyenv/bin/python ./fmu_init.py
```
```
1. p2p only         on-aircraft link only; no external server
2. external only    one global or site broker; no p2p telemetry
3. p2p + external   p2p primary plus the external server as mqtt2 (dual telemetry)
```
Mode 2 and 3 then ask which server profile (`config_templates/servers/`) and
whether the uplink is wifi or wwan. This is the only path that configures
`mqtt2`; `fmu_init.py --help` has the full matrix.

Picking the **local** site server also asks for its address and CA path — the
values in `config_templates/servers/local.yaml` are an example from one site,
not a default, so a first-time unit must be given the real ones or its broker
and MySQL registration will both point at the wrong host. The CA is only warned
about if it is not on the unit yet; copy it across before starting services.

The flags still work and skip the menu, keeping the older behaviour where
`mqtt2` is left alone:

Config using WIFI
```
.pyenv/bin/python ./fmu_init.py -i wifi
```
Config using 4G
```
.pyenv/bin/python ./fmu_init.py -i wwan
```


## Deploy (run automatically)
Need 2 terminal and run at the same time
```
cd /home/avilon/fmc_rpi_script/service
./deploy.sh
```
stop service
```
./stop_all_services.sh
```
show status
```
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
