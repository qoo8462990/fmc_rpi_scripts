# /home/avilon/quectel-CM/quectel-CM -s internet
# exit
# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
#     echo "IPv4 is up, no need to do anything"
#     exit
# else
#     echo "IPv4 is down, run dialing"
# fi

#!/bin/bash

# Absolute path to config.yaml


#!/bin/bash

# Absolute path to config.yaml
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

# Print the value of 'type'
if [ -n "$type_value" ]; then
    echo "The type is: $type_value"

        # Check if type_value is "wifi" or "wwan"
    if [[ "$type_value" == "wwan" || "$type_value" == "p2p" ]]; then
        if ip link show usb0 > /dev/null 2>&1; then
            echo "usb0 exists. Bringing it down..."
	    # donot disable usb0 now!
            # ifconfig usb0 down
            echo "usb0 is now down."
        else
            echo "usb0 does not exist. Nothing to do."
        fi

        echo "This is either a wifi or wwan connection."
        # Add your commands here for wifi or wwan connection

        module=/dev/QUECTEL_AT
        if [ -c "$module" ]; then
            echo "QUECTEL Device detected"
            echo -e "\nnameserver 8.8.8.8" >> /etc/resolv.conf

            ifconfig wwan0 down; 
            raw_ip=/sys/class/net/wwan0/qmi/raw_ip
            if [ -c "$raw_ip" ]; then
                echo Y > /sys/class/net/wwan0/qmi/raw_ip
            fi
            systemctl restart mqtt_avicon.service
            /home/avilon/quectel-CM/quectel-CM -s internet.iot
        fi

        echo 1bc7 1060 > /sys/bus/usb-serial/drivers/option1/new_id
        echo 1bc7 1061 > /sys/bus/usb-serial/drivers/option1/new_id
        echo 1bc7 1062 > /sys/bus/usb-serial/drivers/option1/new_id
        echo 1bc7 1063 > /sys/bus/usb-serial/drivers/option1/new_id

        module2=/dev/TELIT_MBIM
        if [ -c "$module2" ]; then
            echo "TELIT Device detected"
            echo -e "\nnameserver 8.8.8.8" >> /etc/resolv.conf

            ifconfig wwan0 down; 
            raw_ip=/sys/class/net/wwan0/qmi/raw_ip
            if [ -c "$raw_ip" ]; then
                echo Y > /sys/class/net/wwan0/qmi/raw_ip
            fi
            systemctl restart mqtt_avicon.service
            /home/avilon/quectel-CM/quectel-CM -s internet.iot
        fi

    else
        echo "This is not a wifi or wwan connection."
        ifconfig wwan0 down # prevent 4g block the usb for axonv2
        # ifconfig usb0 down
        # Add your commands here for other types of connections
    fi

else
    echo "Type not found in config.yaml or internet section does not exist."
fi

