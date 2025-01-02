#!/bin/bash
set -e  # Exit on error

# Configuration
SEARCH_KEY="displayserial36"
HOSTNAME_SUFFIX="-avilon"

# Check if file is passed as an argument
if [ "$#" -ne 1 ]; then
    echo "Usage: $0 /path/to/file.txt"
    exit 1
fi

TARGET_FILE="$1"

# Check if the target file exists
if [ ! -f "$TARGET_FILE" ]; then
    echo "Error: File $TARGET_FILE not found!"
    exit 1
fi

# Extract the value from the file using awk
NEW_HOSTNAME=$(awk -F'=' -v key="$SEARCH_KEY" '$1 ~ key {gsub(/^[ \t]+|[ \t]+$/, "", $2); print $2}' "$TARGET_FILE")

if [ -z "$NEW_HOSTNAME" ]; then
    echo "Error: Key '$SEARCH_KEY' not found in $TARGET_FILE or value is empty."
    exit 1
fi

# Append suffix to hostname
FINAL_HOSTNAME="${NEW_HOSTNAME}${HOSTNAME_SUFFIX}"

echo "Setting hostname to $FINAL_HOSTNAME..."

# Set the new hostname
sudo hostnamectl set-hostname "$FINAL_HOSTNAME"

# Update /etc/hosts to reflect the new hostname
sudo sed -i "s/127.0.1.1.*/127.0.1.1 $FINAL_HOSTNAME/" /etc/hosts

# Ensure localhost exists
if ! grep -q "127.0.0.1" /etc/hosts; then
    echo "127.0.0.1 localhost" | sudo tee -a /etc/hosts
fi

echo "Hostname updated to $FINAL_HOSTNAME and /etc/hosts updated."

# Restart hostname service to apply changes
sudo systemctl restart systemd-hostnamed

# Restart Avahi if installed
if systemctl list-units --full -all | grep -Fq "avahi-daemon.service"; then
    sudo systemctl restart avahi-daemon
    echo "Avahi restarted."
fi
