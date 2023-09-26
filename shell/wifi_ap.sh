ifconfig wlan0 down
sleep 1
# $flag = 'on'
# while [ "$flag" != 'on' -a "$flag" != 'off' ]; do
#     echo -e "\e[31mPlease enter the correct command!\e[0m"
#     read -p "Please enter again:" flag
# done

# Get network card name #
network_card=$(iw dev | grep -o wl.*)
# Start-up hostapd #
hostapd -dddd -B /data/misc/wifi/hostapd.conf

# Enable network card #
ifconfig $network_card 192.168.3.1 up

# Stop systemd-resolved service #
systemctl stop systemd-resolved

# Start-up dnsmasq #
dnsmasq -i wlan0 -l /data/dnsmasq.leases --no-daemon --no-resolv \
--no-poll --dhcp-range=192.168.3.100,192.168.3.200,1h &

# Forwarding configuration #
echo 1 > /proc/sys/net/ipv4/ip_forward
iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE

