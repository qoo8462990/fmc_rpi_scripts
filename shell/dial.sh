# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
#     echo "IPv4 is up, no need to do anything"
# else
#     echo "IPv4 is down, run dialing"
# fi

module=/dev/QUECTEL_AT
if [ -c "$module" ]; then
    echo "QUECTEL Device detected"
    echo -e "\nnameserver 8.8.8.8" >> /etc/resolv.conf

    ifconfig wwan0 down; 

    raw_ip=/sys/class/net/wwan0/qmi/raw_ip
    if [ -c "$raw_ip" ]; then
        echo Y > /sys/class/net/wwan0/qmi/raw_ip
    fi

    /home/avilon/quectel-CM/quectel-CM -s internet
fi  
