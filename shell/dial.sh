if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up, no need to do anything"
else
    echo "IPv4 is down, run dialing"
fi

echo -e "\nnameserver 8.8.8.8" >> /etc/resolv.conf

ifconfig wwan0 down; 
echo Y > /sys/class/net/wwan0/qmi/raw_ip && /home/avilon/quectel-CM/quectel-CM -s internet

