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
tti_log=/home/avilon/logs/4g_time_to_internet.log
boot_online_logged=""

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

# The modem drops off USB and re-enumerates up to twice during boot (seen at
# ~28s and ~34s uptime). A dial started across a re-enumeration fails, and one
# started a few seconds after it can get an IP with a dead data path (RX 0).
# Wait until the USB device number has stayed the same for 10s.
modem_devnum() {
    cat /sys/class/usbmisc/cdc-wdm0/device/../devnum 2>/dev/null
}

wait_modem_stable() {
    local last="" stable=0 waited=0
    while [ "$waited" -lt 60 ]; do
        local cur=$(modem_devnum)
        if [ -n "$cur" ] && [ "$cur" == "$last" ]; then
            stable=$((stable+1))
            [ "$stable" -ge 10 ] && return 0
        else
            [ -n "$last" ] && [ -n "$cur" ] && echo "modem re-enumerated (usb devnum $last -> $cur)"
            stable=0
            last=$cur
        fi
        sleep 1
        waited=$((waited+1))
    done
    echo "modem not stable after 60s, dialing anyway"
}

dial_auto_apn() {
    # ModemManager probes /dev/cdc-wdm0 for ~30s after boot. It never manages
    # this modem ("No modems were found") but it makes quectel-CM init fail
    # (EAGAIN) and, when its probe aborts, closes the MBIM session under an
    # already-dialed link: wwan0 keeps its IP but RX stays 0 forever.
    systemctl stop ModemManager.service 2>/dev/null

    local apns=("internet.iot" "internet")

    # try the APN that worked last time first
    if [ -f "$last_apn_file" ] && [ "$(cat "$last_apn_file")" == "internet" ]; then
        apns=("internet" "internet.iot")
    fi

    local idx=0
    while true; do
        local apn=${apns[$idx]}
        wait_modem_stable
        echo "Dialing with APN: $apn"
        /home/avilon/quectel-CM/quectel-CM -s "$apn" &
        local cm_pid=$!

        # wait for the connection to come up, then decide what to do:
        # - PDN activated (wwan0 has an IP) but no traffic 20s later: dead
        #   data session (traffic normally passes within seconds); redial the
        #   same APN, since the network accepted it.
        # - registered but no IP after 30s: data call is being rejected
        #   (e.g. NwError 33 wrong APN), switch.
        # - still searching: not the APN's fault, keep the dial running, but a
        #   wrong-APN reject also detaches us into searching, so cap at 90s.
        local online=0
        local ip_seen=0
        local ip_ts=0
        local cm_died=0
        local start_ts=$(date +%s)
        local waited=0
        # wall clock, not loop counts: the curl timeouts and AT probes inside
        # one iteration can take 10s+, which made a "90s" window last minutes
        while [ "$waited" -lt 90 ]; do
            sleep 3
            waited=$(( $(date +%s) - start_ts ))
            if ! kill -0 "$cm_pid" 2>/dev/null; then
                echo "quectel-CM exited unexpectedly"
                cm_died=1
                break
            fi
            if check_online; then
                online=1
                break
            fi
            if [ "$ip_seen" -eq 0 ] && ip -4 addr show wwan0 2>/dev/null | grep -q "inet "; then
                ip_seen=1
                ip_ts=$(date +%s)
            fi
            if [ "$ip_seen" -eq 1 ] && [ $(( $(date +%s) - ip_ts )) -ge 20 ]; then
                break
            fi
            if [ "$waited" -ge 30 ] && [ "$ip_seen" -eq 0 ] && module_registered; then
                echo "registered but no data call after ${waited}s"
                break
            fi
        done

        if [ "$online" -eq 1 ]; then
            echo "Internet is up with APN: $apn"
            echo "$apn" > "$last_apn_file"
            # time-to-internet per boot, first success only; average with:
            # awk -F'uptime=' '{split($2,a," ");s+=a[1];n++} END{print s/n}' <log>
            # skip after 600s uptime: a manual service restart is not a boot
            if [ -z "$boot_online_logged" ] && [ "$(cut -d. -f1 /proc/uptime)" -lt 600 ]; then
                boot_online_logged=1
                mkdir -p "$(dirname "$tti_log")"
                echo "$(date '+%F %T') uptime=$(cut -d' ' -f1 /proc/uptime) apn=$apn" >> "$tti_log"
                # flush now: the board is often power-cycled within ~30s, before
                # writeback, which leaves the file 0 bytes after the next boot
                sync "$tti_log"
            fi
            wait "$cm_pid"   # keep attached; if quectel-CM dies, redial
            echo "quectel-CM exited, redialing..."
        elif [ "$cm_died" -eq 1 ]; then
            # quectel-CM dying (modem busy at boot, usb hiccup) says nothing
            # about the APN: retry the SAME one instead of switching away
            wait "$cm_pid" 2>/dev/null
            echo "retrying APN: $apn"
            sleep 2
        elif [ "$ip_seen" -eq 1 ]; then
            # the network granted an IP, so the APN was accepted; no traffic
            # means a dead data session, not a wrong APN: redial the same one
            echo "IP assigned but no traffic with APN: $apn, redialing"
            kill "$cm_pid" 2>/dev/null
            wait "$cm_pid" 2>/dev/null
            sleep 2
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

