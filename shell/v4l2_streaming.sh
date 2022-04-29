if ping -q -c 1 -W 1 8.8.8.8 >/dev/null; then
    echo "IPv4 is up"
    /home/avilon/camera-app-v4l2/cmd/rb5/rb5
else
    echo "IPv4 is down"
fi


