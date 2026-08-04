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

# Dial with APN auto switch: user may have a SIM using "internet" or "internet.iot".
# Try one APN, check internet through wwan0, switch to the other APN if it fails.
last_apn_file=/var/tmp/4g_last_good_apn

# NOTE: the ping on the device does not support -I (bind interface),
# so use curl bound to wwan0. https to 8.8.8.8 avoids depending on DNS
# (8.8.8.8 does not answer plain http on port 80).
check_online() {
    curl --interface wwan0 -m 5 -s -o /dev/null https://8.8.8.8 \
    || curl --interface wwan0 -m 5 -s -o /dev/null http://www.gstatic.com/generate_204
}

# LTE registered: home (x,1) or roaming (x,5). While still searching (x,2)
# a dial failure is not the APN's fault, so do not switch APN yet.
module_registered() {
    timeout 5 bash -c 'exec 3<>/dev/QUECTEL_AT; printf "AT+CEREG?\r" >&3; sleep 1; timeout 2 cat <&3' 2>/dev/null \
    | grep -qE '\+CEREG: [0-9],[15]'
}

dial_auto_apn() {
    local apns=("internet.iot" "internet")

    # try the APN that worked last time first
    if [ -f "$last_apn_file" ] && [ "$(cat "$last_apn_file")" == "internet" ]; then
        apns=("internet" "internet.iot")
    fi

    local idx=0
    while true; do
        local apn=${apns[$idx]}
        echo "Dialing with APN: $apn"
        /home/avilon/quectel-CM/quectel-CM -s "$apn" &
        local cm_pid=$!

        # wait for the connection to come up. Switch APN after ~30s, but only
        # once the network is registered: killing quectel-CM mid-registration
        # just restarts the attach and never converges, so while the modem is
        # still searching keep waiting (up to ~150s) instead of switching.
        local online=0
        local waited=0
        while [ "$waited" -lt 150 ]; do
            sleep 3
            waited=$((waited+3))
            if ! kill -0 "$cm_pid" 2>/dev/null; then
                echo "quectel-CM exited unexpectedly"
                break
            fi
            if check_online; then
                online=1
                break
            fi
            if [ "$waited" -ge 30 ] && module_registered; then
                echo "registered but no internet after ${waited}s"
                break
            fi
        done

        if [ "$online" -eq 1 ]; then
            echo "Internet is up with APN: $apn"
            echo "$apn" > "$last_apn_file"
            wait "$cm_pid"   # keep attached; if quectel-CM dies, redial
            echo "quectel-CM exited, redialing..."
        else
            echo "No internet with APN: $apn, switching APN"
            kill "$cm_pid" 2>/dev/null
            wait "$cm_pid" 2>/dev/null
            idx=$(( (idx + 1) % 2 ))
        fi
    done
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
            # systemctl restart mqtt_avicon.service
            dial_auto_apn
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
            # systemctl restart mqtt_avicon.service
            dial_auto_apn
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

