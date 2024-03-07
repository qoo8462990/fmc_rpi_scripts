#!/bin/bash
zz
# Define the base directory path
PHOTO_PATH="/sdcard/photo/rgb"

# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"
    # echo "API Key: $1"
    # echo "Drone Serial: $2"
    # echo "Lat: $3, Lon: $4, Alt: $5, Heading: $6, roll: $7, pitch: $8, time: $9,"
    echo "Email: ${10} "
    echo "Pilot: ${11} "
    echo "Group: ${12} "

    # if mount | grep /sdcard > /dev/null; then
      
    echo "SD Card is mount"
        echo "Take a RGB Picture"
        curl localhost:11112/gst/snapshot-geotag\?lat\=$3\&lng\=$4\&alt\=$5\&heading\=$6\&roll\=$7\&pitch\=$8\&timestamp\=1
        OUTPUT2=$(ls -Art "$PHOTO_PATH" | tail -n 1)
        curl localhost:11111/gst/snapshot-geotag\?lat\=$3\&lng\=$4\&alt\=$5\&heading\=$6\&roll\=$7\&pitch\=$8\&timestamp\=1
        ls -Art "$PHOTO_PATH" | tail -n 1

        sleep 1
        OUTPUT=$(ls -Art "$PHOTO_PATH" | tail -n 1)
        # echo "${OUTPUT}"

        if [ -d "$PHOTO_PATH/publish" ] 
        then
            echo "ifttt folder exist" 
        else
            echo "Create ifttt temp folder"
            mkdir "$PHOTO_PATH/publish"
            mkdir "$PHOTO_PATH/publish/tmp"
        fi
        cp "$PHOTO_PATH/${OUTPUT}" "$PHOTO_PATH/publish"
        cp "$PHOTO_PATH/${OUTPUT}" "$PHOTO_PATH/publish/tmp"
        rm "$PHOTO_PATH/${OUTPUT}" 

        cp "$PHOTO_PATH/${OUTPUT2}" "$PHOTO_PATH/publish"
        cp "$PHOTO_PATH/${OUTPUT2}" "$PHOTO_PATH/publish/tmp"
        rm "$PHOTO_PATH/${OUTPUT2}" 

        sleep 1
        echo "Compress picture to 1M"
        jpegoptim --size=1000k "$PHOTO_PATH/publish/tmp/${OUTPUT}" 

        now=$(date +%F@%H:%M:%S)
        NEWLINE=$'\n'
        STR="message=：${NEWLINE}Time： $now${NEWLINE}S/N： $2${NEWLINE}Group： ${12}${NEWLINE}Email： ${10}${NEWLINE}Pilot： ${11}${NEWLINE}Flight Height: $5m${NEWLINE}Location： http://maps.google.com/maps?z=12&t=m&q=loc:$3+$4${NEWLINE}"

        curl -X POST \
            -H "Authorization: Bearer $1" \
            -F "$STR"\
            -F "imageFile=@$PHOTO_PATH/publish/tmp/${OUTPUT}" \
            https://notify-api.line.me/api/notify
        rm "$PHOTO_PATH/publish/tmp/${OUTPUT}"

    # else
        echo "SD Card is not mount"
        exit
    # fi
    
# else
#     echo "IPv4 is down"
# fi