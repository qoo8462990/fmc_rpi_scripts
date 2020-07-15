# 480p 25fps
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 1600 -ex auto -awb auto -t 0 -vs -w 640 -h 480 -b 4000000 -fps 20 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/video_streaming/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"

# 720p 20fps  
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 1600 -ex auto -awb auto -t 0 -vs -w 1280 -h 720 -b 4000000 -fps 20 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/video_streaming/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"

# 960p 20fps 
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 400 -ex auto -awb auto -t 0 -vs -w 1440 -h 960 -b 2000000 -fps 15 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/video_streaming/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"

# 1440x1080p 20fps 
# raspivid -fl -pf high -vf -vs -hf -ev 5 -ISO 1600 -ex auto -awb auto -t 0 -vs -w 1440 -h 1080 -b 4000000 -fps 15 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/video_streaming/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/video_streaming/configuration) live=1"

# 1920x1080p 20fps
raspivid -fl -pf high -vf -vs -hf -ex auto -awb auto -t 0 -vs $(sed -n '11p' /dev/shm/configuration/configuration) $(sed -n '12p' /dev/shm/configuration/configuration) $(sed -n '13p' /dev/shm/configuration/configuration) $(sed -n '14p' /dev/shm/configuration/configuration) $(sed -n '15p' /dev/shm/configuration/configuration) $(sed -n '16p' /dev/shm/configuration/configuration) -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://avilon:avilon@$(sed -n '2p'  /dev/shm/configuration/configuration)/avilon_security/$(sed -n '1p'  /dev/shm/configuration/configuration)$(grep -i serial /proc/cpuinfo | cut -d : -f2) live=1"

