#!/bin/bash

# Set the new value for the 'type' key
new_type_value=$1

# Specify the path to your YAML file
yaml_file="/home/avilon/fmu-core/cmd/rb5/config.yaml"


if [ "$new_type_value" == "wwan" ]; then
    wwan_setup="true"
    systemctl start 4g_online.service
elif [ "$new_type_value" == "wifi" ]; then
    wwan_setup="false"
    systemctl stop 4g_online.service
else
    echo "Invalid new_type_value. Exiting..."
    exit 1
fi


# Use yq to modify the 'type' key in the YAML file
sed -i "/^internet:/,/^  type:/ s/\(  type:\s*\).*/\1$new_type_value/" "$yaml_file"
sed -i "/^fmu_info:/,/^  enable:/ s/\(  enable:\s*\).*/\1$wwan_setup/" "$yaml_file"

systemctl restart 4g_online.service
systemctl restart mqtt_avicon.service