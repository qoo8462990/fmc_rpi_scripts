# # 480p 25fps 0.3s< ultrfast
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 400 -ex auto -awb auto -t 0 -vs -w 640 -h 480 -b 2000000 -fps 20 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(cat /home/pi/fmc_rpi_scripts/video_streaming/server_url)/avilon_security/$(cat /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"
# # 480p 30fps 0.5s< smooth
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 400 -ex auto -awb auto -t 0 -vs -w 640 -h 480 -b 2500000 -fps 25 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(cat /home/pi/fmc_rpi_scripts/video_streaming/server_url)/avilon_security/$(cat /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"

# # 720p 20fps 0.5s< 
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 400 -ex auto -awb auto -t 0 -vs -w 960 -h 720 -b 2000000 -fps 20 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(cat /home/pi/fmc_rpi_scripts/video_streaming/server_url)/avilon_security/$(cat /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"

# # 960p 20fps 1s< 
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 400 -ex auto -awb auto -t 0 -vs -w 1440 -h 960 -b 2000000 -fps 15 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(cat /home/pi/fmc_rpi_scripts/video_streaming/server_url)/avilon_security/$(cat /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"

# 1440x1080p 20fps 1s
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 1600 -ex auto -awb auto -t 0 -vs -w 1440 -h 1080 -b 2000000 -fps 15 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(cat /home/pi/fmc_rpi_scripts/video_streaming/server_url)/avilon_security/$(cat /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"
# # 1920x1080p 15fps 1s blur
raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 400 -ex auto -awb auto -t 0 -vs -w 1920 -h 1080 -b 8000000 -fps 20 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(cat /home/pi/fmc_rpi_scripts/video_streaming/server_url)/avilon_security/$(cat configuration) live=1"
