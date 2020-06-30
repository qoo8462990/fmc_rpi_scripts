omxplayer -o alsa rtmp://avilon:avilon@$(sed -n '2p'  /dev/shm/configuration)/avilon_security_audio/$(sed -n '31p'  /dev/shm/configuration) 
