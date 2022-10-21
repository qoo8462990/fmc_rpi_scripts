if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"
    sleep 1
    video=/dev/video2
    if [ -c "$video" ]; then
        /home/avilon/camera-app-v4l2/cmd/rb5/rb5
    else
        echo "video2 mount point not exist"
    fi  
else
    echo "IPv4 is down"
fi


