config_file="/home/avilon/fmu-core/cmd/rb5/config.yaml"

# Function to extract value from YAML
extract_value() {
    local key="$1"
    local filename="$2"
    local value=$(sed -n -E "s/^\s*$key:\s*(.*)/\1/p" "$filename")
    echo "$value"
}

# Extract the 'type' value from the 'internet' section
type_value=$(extract_value "type" "$config_file")
if [ "$type_value" = "wwan" ]; then
    echo 'Using wwan now, can switch wifi to AP mode'
else
    echo 'Using wifi now, cannot switch wifi to AP mode'
    exit
fi

network_card=$(iw dev | grep -o wl.*)

ifconfig $network_card down
sleep 1

# Path to the config file
config_file="/home/avilon/fmc_rpi_scripts/config.ini"

# Extract the value associated with displayserial36 using grep, sed, and tr
ssid=$(grep -a 'displayserial36' "$config_file" | sed 's/displayserial36 *= *//' | tr -d '[:space:]')

# Print the serial number
echo "Serial number is SSID: $ssid"

sed -i 's/^ssid=.*/ssid='"avilon$ssid"'/g' /data/misc/wifi/hostapd.conf
sed -i 's/^wpa_passphrase=.*/wpa_passphrase='"$ssid"'/g' /data/misc/wifi/hostapd.conf

pgrep wpa_supplicant | xargs kill -9 &>/dev/null
pgrep hostapd | xargs kill -9 &>/dev/null
pgrep dnsmasq | xargs kill -9 &>/dev/null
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