video=/dev/video1
if [ -c "$video" ]; then
    echo "$video exists."
    # thermal cam
	# ffmpeg -i /dev/video0 $(sed -n '11p' /home/pi/fmc_rpi_scripts/configuration) $(sed -n '12p' /home/pi/fmc_rpi_scripts/configuration) -tune zerolatency -preset ultrafast -c:v h264_omx -vf "vflip,hflip" -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/configuration)_web live=1"
	# ffmpeg -i /dev/video0 -tune zerolatency -preset ultrafast -c:v h264_omx -vf "vflip,hflip" -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/configuration)_web live=1"
	# ffmpeg -f v4l2 -i /dev/video0 -framerate 9 -s 640x480 -b 1200000 -tune zerolatency  -preset fast -c:v h264_omx -vf "vflip,hflip" -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/configuration)_web live=1"
	# ffmpeg -reconnect_delay_max 2 -f v4l2 -i /dev/video0 -framerate 9 -s 640x480 -b 1200000 -tune zerolatency  -preset fast -c:v h264_omx -vf "vflip,hflip" -f flv -y "rtmp://avilon:avilon@$(sed -n '2p' /home/pi/fmc_rpi_scripts/configuration)/avilon_security/$(sed -n '1p' /home/pi/fmc_rpi_scripts/configuration)_web live=1"
	ffmpeg -i /dev/video1 -tune zerolatency -preset fast -vf "vflip,hflip" -f flv -y "rtmp://avilon:avilon@$(sed -n '2p'  /dev/shm/configuration/configuration)/avilon_security/$(sed -n '1p' /dev/shm/configuration/configuration)_web live=1"
	# ffmpeg -f v4l2 -i /dev/video0 -framerate 9 -s 160x120 -b 900k  -tune zerolatency -preset fast -vf "vflip,hflip" -c:v h264_omx -f flv -y "rtmp://avilon:avilon@$(sed -n '2p'  /dev/shm/configuration/configuration)/avilon_security/$(sed -n '1p' /dev/shm/configuration/configuration)_web live=1"
	
	
	# rgb cam
	#ffmpeg -i /dev/video1 -framerate 30 -s 1280x720 -b 1200000 -tune zerolatency  -preset fast -c:v h264_omx -vf "transpose=1" -f flv -y "rtmp://avilon:avilon@dronenet.avilon.io/avilon_security/$(cat /home/pi/fmc_rpi_scripts/video_streaming/configuration)_web live=1"
	
	# ffmpeg -re -i /dev/video0  -acodec libmp3lame  -ar 44100 -b:a 128k -pix_fmt yuv420p -profile:v baseline -s 426x240 -bufsize 2048k -vb 400k -maxrate 800k -deinterlace -vcodec libx264 -preset fast -g 30 -r 30 -f flv "rtmp://dronenet.avilon.io:1935/avilon_security/avicon1"
	# ffmpeg -f v4l2 -i /dev/video0 -framerate 15 -s 640x480 -b 900k  -tune zerolatency -c:v h264_omx -f flv -y "rtmp://139.162.123.182/avilon_security/avicon1 live=1"
	# ffmpeg -re -i /dev/video0  -b:a 128k -pix_fmt yuv420p -profile:v baseline -vcodec libx264 -preset fast -g 30 -r 30 -f flv "rtmp://avilon:avilon@dronenet.avilon.io:1935/avilon_security/avicon1"
	# ffmpeg -ar 44100 -ac 2 -acodec pcm_s16le -f s16le -ac 2 -i /dev/zero -f v4l2 -thread_queue_size 10240 -codec:v h264 -s 1920x1080 -i /dev/video0 -codec:v copy -codec:a copy -f flv rtmp://a.rtmp.youtube.com/live2/*key_removed*
	
	# // tune cmd
	# ffmpeg -i /dev/video0 -framerate 30 -s 1280x720 -b 1200000 -tune zerolatency -preset fast -vcodec libx264  -f flv -y "rtmp://avilon:avilon@dronenet.avilon.io/avilon_security/avicon4 live=1"
	
	# ffmpeg -i /dev/video0 -framerate 30 -s 160x120   -b 1200000 -tune zerolatency -preset fast -vcodec libx264  -f flv -y "rtmp://avilon:avilon@dronenet.avilon.io/avilon_security/avicon2 live=1"

else 
    echo "$video does not exist."
fi


