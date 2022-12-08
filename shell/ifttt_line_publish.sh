#!/bin/bash
if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"
    # echo "API Key: $1"
    # echo "Drone Serial: $2"
    # echo "Lat: $3, Lon: $4, Alt: $5, Heading: $6, roll: $7, pitch: $8, time: $9,"

    if mount | grep /sdcard > /dev/null; then
        echo "SD Card is mount"
        echo "Take a RGB Picture"
        curl localhost:11111/gst/snapshot-geotag\?lat\=$3\&lng\=$4\&alt\=$5\&heading\=$6\&roll\=$7\&pitch\=$8\&timestamp\=1
        ls -Art /sdcard/photo/ | tail -n 1

        sleep 5
        OUTPUT=$(ls -Art /sdcard/photo/ | tail -n 1)
        # echo "${OUTPUT}"

        echo "Compress picture to 1M"
        jpegoptim --size=1000k /sdcard/photo/${OUTPUT} 
        mv /sdcard/photo/${OUTPUT} /ifttt.jpg

        now=$(date +%F@%H:%M:%S)
        NEWLINE=$'\n'
        STR="message=：${NEWLINE}Time： $now${NEWLINE}S/N： $2${NEWLINE}Flight Height: $5m${NEWLINE}Location： http://maps.google.com/maps?z=12&t=m&q=loc:$3+$4${NEWLINE}"

        curl -X POST \
            -H "Authorization: Bearer $1" \
            -F "$STR"\
            -F "imageFile=@/ifttt.jpg" \
            https://notify-api.line.me/api/notify

        rm /ifttt.jpg
    else
        echo "SD Card is not mount"
        exit
    fi
    
else
    echo "IPv4 is down"
fi
