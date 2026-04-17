sudo systemctl stop 4g_online.service
sudo systemctl stop mqtt_avicon.service
# sudo systemctl stop serial_port.service
sudo systemctl stop fmu_control.service
# sudo systemctl stop service_check.service
# sudo systemctl stop video_streaming.service
# sudo systemctl stop video_streaming_webcam.service
# sudo systemctl stop video_player.service
sudo systemctl stop ntrip_client.service
sudo systemctl stop rtk_rover_correction.service
sudo systemctl stop qmmf_streaming.service
sudo systemctl stop qmmf_streaming_camera_2.service
sudo systemctl stop v4l2_streaming.service
sudo systemctl stop upgrade.service
sudo systemctl stop vio_mission.service
sudo systemctl stop dronen_api.service
sudo systemctl stop wifi_ap.service
sudo systemctl stop ppk_recorder.service

sudo systemctl disable 4g_online.service
sudo systemctl disable mqtt_avicon.service
# sudo systemctl stop serial_port.service
sudo systemctl disable fmu_control.service
# sudo systemctl stop service_check.service
# sudo systemctl stop video_streaming.service
# sudo systemctl stop video_streaming_webcam.service
# sudo systemctl stop video_player.service
sudo systemctl disable ntrip_client.service
sudo systemctl disable rtk_rover_correction.service
sudo systemctl disable qmmf_streaming.service
sudo systemctl disable qmmf_streaming_camera_2.service
sudo systemctl disable v4l2_streaming.service
sudo systemctl disable upgrade.service
sudo systemctl disable vio_mission.service
sudo systemctl disable wifi_ap.service
sudo systemctl disable dronen_api.service
sudo systemctl disable ppk_recorder.service

sudo sh /home/avilon/fmc_rpi_scripts/lr_wifi_logger/stop.sh
