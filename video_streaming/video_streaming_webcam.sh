#raspivid -o - -t 0 -vf -hf -h 720 -w 1080 -fps 15 -b 2000000 | \
#ffmpeg -re -ar 44100 -ac 2 -acodec pcm_s16le -f s16le -ac 2 -i /dev/zero \
#-f h264 -i - -vcodec copy -acodec aac -ab 128k -g 50 -strict experimental \
#-f flv rtmp://139.162.123.182/live/rasp_avilon_server_streaming
#v4l2-ctl -d /dev/video0 \
#--set-ctrl=exposure_auto=3  \
#--set-ctrl=exposure_auto_priority=1

ffmpeg -f v4l2 -i /dev/video0 -framerate 9 -s 640x480 -b 1200000 -tune zerolatency  -preset fast -c:v h264_omx -vf "transpose=1" -f flv -y "rtmp://dronenet.avilon.io/avilon_security/avicon1_web live=1"

#raspivid -fl -vf -hf -t 0 -vs -w 640 -h 480 -b 1200000 -fps 15 -pf baseline -o - | ffmpeg -f h264 -i - -c copy -preset fast -an -f flv -y "rtmp://139.162.123.182/avilon_security/avicon1 live=1"
#raspivid -n -mm matrix -w 640 -h 480 -fps 15 -hf -vf -g 100 -t 0 -b 500000 -o - | ffmpeg -y  -f h264  -i -  -c:v copy  -map 0:0  -f flv  -rtmp_buffer 1024  -rtmp_live live rtmp://139.162.123.182/live/rasp_avilon_server_streaming
#raspivid -n -mm matrix -w 640 -h 480 -fps 15 -hf -vf -g 100 -t 0 -b 500000 -o- | ffmpeg -y  -f h264  -i -  -c:v copy  -map 0:0  -f flv  -rtmp_buffer 0  -rtmp_live live rtmp://139.162.123.182/live/rasp_avilon_server_streami


