cd /home/avilon/fmc_rpi_scripts/service

echo "depply 4g_online..."
sudo systemctl stop 4g_online.service
sudo cp ./4g_online.service /lib/systemd/system/4g_online.service
sudo chmod 644 /lib/systemd/system/4g_online.service
sudo systemctl daemon-reload
sudo systemctl start 4g_online.service
sudo systemctl enable 4g_online.service
echo "depply mqtt_avicon..."
sudo systemctl stop mqtt_avicon.service
sudo cp ./mqtt_avicon.service /lib/systemd/system/mqtt_avicon.service
sudo chmod 644 /lib/systemd/system/mqtt_avicon.service
sudo systemctl daemon-reload
sudo systemctl start mqtt_avicon.service
sudo systemctl enable mqtt_avicon.service
# echo "depply fmu_control..."
# sudo systemctl stop fmu_control.service
# sudo cp ./fmu_control.service /lib/systemd/system/fmu_control.service
# sudo chmod 644 /lib/systemd/system/fmu_control.service
# sudo systemctl daemon-reload
# sudo systemctl start fmu_control.service
# sudo systemctl enable fmu_control.service
echo "depply upgrade..."
sudo systemctl stop upgrade.service
sudo cp ./upgrade.service /lib/systemd/system/upgrade.service
sudo chmod 644 /lib/systemd/system/upgrade.service
sudo systemctl daemon-reload
sudo systemctl start upgrade.service
sudo systemctl enable upgrade.service
echo "depply vio_mission..."
sudo systemctl stop vio_mission.service
sudo cp ./vio_mission.service /lib/systemd/system/vio_mission.service
sudo chmod 644 /lib/systemd/system/vio_mission.service
sudo systemctl daemon-reload
sudo systemctl start vio_mission.service
sudo systemctl enable vio_mission.service
# drone_api (ADAT / Orin bridge) is OFF by default: it only makes sense on an
# airframe that carries the Orin/ADAT box, and it appends every FCU id-80 packet
# to /sdcard/drone_api.json with no size limit. Set AVILON_ADAT=on (manifest
# install.env) on those airframes. Default off also stops and disables a unit
# that an older deploy left enabled.
AVILON_ADAT="${AVILON_ADAT:-off}"
if [ "$AVILON_ADAT" = "on" ]; then
    echo "depply drone_api (AVILON_ADAT=on)..."
    sudo systemctl stop drone_api.service
    sudo cp ./drone_api.service /lib/systemd/system/drone_api.service
    sudo chmod 644 /lib/systemd/system/drone_api.service
    sudo systemctl daemon-reload
    sudo systemctl start drone_api.service
    sudo systemctl enable drone_api.service
else
    echo "drone_api: off (AVILON_ADAT=$AVILON_ADAT) -- stop + disable"
    sudo systemctl stop drone_api.service 2>/dev/null || true
    sudo systemctl disable drone_api.service 2>/dev/null || true
fi

echo "depply sw_version..."
sudo systemctl stop sw_version.service
sudo cp ./sw_version.service /lib/systemd/system/sw_version.service
sudo chmod 644 /lib/systemd/system/sw_version.service
sudo systemctl daemon-reload
sudo systemctl start sw_version.service
sudo systemctl enable sw_version.service
# echo "depply serial_port..."
# sudo systemctl stop serial_port.service
# sudo cp ./serial_port.service /lib/systemd/system/serial_port.service
# sudo chmod 644 /lib/systemd/system/serial_port.service
# sudo systemctl daemon-reload
# sudo systemctl stop serial_port.service
# sudo systemctl enable serial_port.service
# echo "depply service_check..."
# sudo systemctl stop service_check.service
# sudo cp ./service_check.service /lib/systemd/system/service_check.service
# sudo chmod 644 /lib/systemd/system/service_check.service
# sudo systemctl daemon-reload
# sudo systemctl start service_check.service
# sudo systemctl enable service_check.service
# echo "depply 4g_ppp_replace..."
# sudo systemctl stop 4g_ppp_replace.service
# sudo cp ./4g_ppp_replace.service /lib/systemd/system/4g_ppp_replace.service
# sudo chmod 644 /lib/systemd/system/4g_ppp_replace.service
# sudo systemctl daemon-reload
# sudo systemctl start 4g_ppp_replace.service
# sudo systemctl enable 4g_ppp_replace.service
# echo "depply video_streaming..."
# sudo systemctl stop video_streaming.service
# sudo cp ./video_streaming.service /lib/systemd/system/video_streaming.service
# sudo chmod 644 /lib/systemd/system/video_streaming.service
# sudo systemctl daemon-reload
# sudo systemctl start video_streaming.service
# sudo systemctl enable video_streaming.service
# echo "depply video_webcam_streaming..."
# sudo systemctl stop video_streaming_webcam.service
# sudo cp ./video_streaming_webcam.service /lib/systemd/system/video_streaming_webcam.service
# sudo chmod 644 /lib/systemd/system/video_streaming_webcam.service
# sudo systemctl daemon-reload
# # sudo systemctl start video_streaming_webcam.service
# sudo systemctl enable video_streaming_webcam.service

# echo "depply video_player..."
# sudo systemctl stop video_player.service
# sudo cp ./video_player.service /lib/systemd/system/video_player.service
# sudo chmod 644 /lib/systemd/system/video_player.service
# sudo systemctl daemon-reload
# sudo systemctl start video_player.service
# sudo systemctl enable video_player.service


echo "depply qmmf_streaming..."
sudo systemctl stop qmmf_streaming.service
sudo cp ./qmmf_streaming.service /lib/systemd/system/qmmf_streaming.service
sudo chmod 644 /lib/systemd/system/qmmf_streaming.service
sudo systemctl daemon-reload
sudo systemctl start qmmf_streaming.service
sudo systemctl enable qmmf_streaming.service

echo "depply qmmf_streaming_camera_2..."
sudo systemctl stop qmmf_streaming_camera_2.service
sudo cp ./qmmf_streaming_camera_2.service /lib/systemd/system/qmmf_streaming_camera_2.service
sudo chmod 644 /lib/systemd/system/qmmf_streaming_camera_2.service
sudo systemctl daemon-reload
sudo systemctl start qmmf_streaming_camera_2.service
sudo systemctl enable qmmf_streaming_camera_2.service


echo "depply v4l2_streaming..."
sudo systemctl stop v4l2_streaming.service
sudo cp ./v4l2_streaming.service /lib/systemd/system/v4l2_streaming.service
sudo chmod 644 /lib/systemd/system/v4l2_streaming.service
sudo systemctl daemon-reload
sudo systemctl start v4l2_streaming.service
sudo systemctl enable v4l2_streaming.service

echo "depply wifi_ap..."
sudo systemctl stop wifi_ap.service
sudo cp ./wifi_ap.service /lib/systemd/system/wifi_ap.service
sudo chmod 644 /lib/systemd/system/wifi_ap.service
sudo systemctl daemon-reload
sudo systemctl start wifi_ap.service
sudo systemctl enable wifi_ap.service

echo "deploy rtk_rover_correction..."
sudo systemctl stop rtk_rover_correction.service
sudo cp ./rtk_rover_correction.service /lib/systemd/system/rtk_rover_correction.service
sudo chmod 644 /lib/systemd/system/rtk_rover_correction.service
sudo systemctl daemon-reload
sudo systemctl disable rtk_rover_correction.service
# sudo systemctl mask rtk_rover_correction.service   

echo "deploy ntrip_client..."
sudo systemctl stop ntrip_client.service
sudo cp ./ntrip_client.service /lib/systemd/system/ntrip_client.service
sudo chmod 644 /lib/systemd/system/ntrip_client.service
sudo systemctl daemon-reload
sudo systemctl disable ntrip_client.service
# sudo systemctl mask ntrip_client.service           


# echo "depply deploy..."
# sudo systemctl stop deploy.service
# sudo cp ./ntrip_client.service /lib/systemd/system/deploy.service
# sudo chmod 644 /lib/systemd/system/deploy.service
# sudo systemctl daemon-reload
# sudo systemctl stop deploy.service
# sudo systemctl enable deploy.service
sudo sh ../setup_hostname.sh ../config.ini

# SD card mount + ppk_recorder. Delegated to deploy_sdcard.sh: ppk_recorder.service
# is now BindsTo=/WantedBy=sdcard.mount, so it must NOT be enabled or started
# standalone here -- the card, via sdcard.mount, is what starts and stops it.
# deploy_sdcard.sh installs sdcard.mount, ppk_recorder.service and the neutralised
# udev rule together, and is idempotent, so re-running deploy.sh is safe.
echo "depply sdcard.mount + ppk_recorder.service..."
sudo bash ./deploy_sdcard.sh || echo "WARNING: deploy_sdcard.sh failed -- see output above"

# Size-bounded syslog: "maxsize 100M" in /etc/logrotate.d/rsyslog + an hourly
# logrotate timer. Idempotent, like deploy_sdcard.sh.
echo "depply syslog size bound (logrotate-hourly.timer)..."
sudo bash ./deploy_logrotate.sh || echo "WARNING: deploy_logrotate.sh failed -- see output above"
