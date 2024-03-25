# if ping -q -c 1 -W 1 www.google.com >/dev/null; then
    echo "IPv4 is up"

    video=/dev/iTL612
    if [ -c "$video" ]; then
        echo "iTL612 detected"
        /home/avilon/camera-app/cmd/rb5/rb5 -config /home/avilon/camera-app/cmd/rb5/config_thermal.yaml
    fi  

    video=/dev/video2
    if [ -c "$video" ]; then
        echo "some v4l2 may exist"
    else
        echo "no camera is there"
        exit
    fi  

    video=/dev/video0
    # check which port is v4l2 port 
    if [ -c "$video" ]; then
        output=$(v4l2-ctl -d /dev/video0 --list-formats-ext)
        # echo ${output}
        if [ $? -eq 0 ]; then
            echo "v4l2 is video0"
            video=/dev/video0
            sed -i '/device:/c\  device: /dev/video0' /home/avilon/camera-app-v4l2/cmd/rb5/config.yaml
        else
            echo "v4l2 is not video0"
            output=$(v4l2-ctl -d /dev/video2 --list-formats-ext)
            # echo ${output}
            if [ $? -eq 0 ]; then
                echo "v4l2 is video2"
                video=/dev/video2
                sed -i '/device:/c\  device: /dev/video2' /home/avilon/camera-app-v4l2/cmd/rb5/config.yaml
            else
                echo "v4l2 is not video2"
            fi
        fi
    fi

    sleep 1
    if [ -c "$video" ]; then
        /home/avilon/camera-app-v4l2/cmd/rb5/rb5 -config /home/avilon/camera-app-v4l2/cmd/rb5/config.yaml
    else
        echo "video mount point not exist, that is not reasonable!!!!!!!!!!!!"
    fi  
# else
#     echo "IPv4 is down"
# fi

