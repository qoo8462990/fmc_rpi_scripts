#!/bin/sh
audio_control_type=$(sed -n '49p'  /dev/shm/configuration/configuration)
audio_play_file=$(sed -n '50p'  /dev/shm/configuration/configuration)

audio_control_type_arr=($(echo "$audio_control_type" | tr '=' '\n'))
echo "${audio_control_type_arr[1]}"

audio_play_file_arr=($(echo "$audio_play_file" | tr '=' '\n'))
echo "${audio_play_file_arr[1]}"

if [ "${audio_control_type_arr[1]}" = "1" ]
then
	echo 'Real Time Megaphone Control'
	omxplayer -o alsa rtmp://avilon:avilon@$(sed -n '2p'  /dev/shm/configuration/configuration)/avilon_security_audio/$(sed -n '31p'  /dev/shm/configuration/configuration) 
elif [ "${audio_control_type_arr[1]}" = "2" ]
then
	echo 'Record File Megaphone Control'
	echo /dev/shm/configuration/file/audio/${audio_play_file_arr[1]}
	omxplayer -o alsa /dev/shm/configuration/file/audio/${audio_play_file_arr[1]}
else
	echo 'Input Error'
fi
