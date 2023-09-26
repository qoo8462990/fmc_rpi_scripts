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

echo 1bc7 1060 > /sys/bus/usb-serial/drivers/option1/new_id
echo 1bc7 1061 > /sys/bus/usb-serial/drivers/option1/new_id
echo 1bc7 1062 > /sys/bus/usb-serial/drivers/option1/new_id
echo 1bc7 1063 > /sys/bus/usb-serial/drivers/option1/new_id

module2=/dev/TELIT_DIAG3
if [ -c "$module2" ]; then
    echo "TELIT Device detected"
    echo -e "\nnameserver 8.8.8.8" >> /etc/resolv.conf

    ifconfig wwan0 down; 
    raw_ip=/sys/class/net/wwan0/qmi/raw_ip
    if [ -c "$raw_ip" ]; then
        echo Y > /sys/class/net/wwan0/qmi/raw_ip
    fi

    /home/avilon/quectel-CM/quectel-CM -s internet
fi
