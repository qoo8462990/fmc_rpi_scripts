if ping -q -c 1 -W 1 8.8.8.8 >/dev/null; then
    echo "IPv4 is up"
    /home/avilon/rb5-release/rb5-video-streaming
else
    echo "IPv4 is down"
fi


