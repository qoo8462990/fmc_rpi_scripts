#!/bin/bash

# --- Configuration Variables ---
# Source device for Avicon logs
AVICON_SOURCE=/dev/sdg1
# Mount target directory for the Avicon device
AVICON_MOUNT_TARGET=/mnt/avicon_log_sda
# Workspace directory where logs will be collected
WORKSPACE=/home/avilon/logging_ws
# Source directory for ROS Logger files
ROS_LOGGER_DIR=/home/avilon/multi_vio_v2_ws/Runtime_Log/

# --- Script Execution ---

# Check if rsync is installed
if ! command -v rsync &> /dev/null
then
    echo "Error: rsync is not installed. Please install it to enable copy progress."
    echo "On Debian/Ubuntu: sudo apt install rsync"
    echo "On RHEL/CentOS: sudo yum install rsync"
    exit 1
fi

# Check if pv (Pipe Viewer) is installed for zip progress
if ! command -v pv &> /dev/null
then
    echo "Warning: pv (Pipe Viewer) is not installed. Zip progress will not be shown."
    echo "To enable zip progress, please install pv:"
    echo "On Debian/Ubuntu: sudo apt install pv"
    echo "On RHEL/CentOS: sudo yum install pv"
    USE_PV_FOR_ZIP="false"
else
    USE_PV_FOR_ZIP="true"
fi


# Create the mount target directory if it doesn't exist
# The -p option prevents an error if the directory already exists.
echo "Ensuring mount target directory exists: $AVICON_MOUNT_TARGET"
mkdir -p "$AVICON_MOUNT_TARGET" || { echo "Error: Failed to create directory $AVICON_MOUNT_TARGET"; return; }

# Mount the device
echo "Attempting to mount $AVICON_SOURCE to $AVICON_MOUNT_TARGET..."
if ! sudo mount "$AVICON_SOURCE" "$AVICON_MOUNT_TARGET"; then
    echo "Error: Failed to mount $AVICON_SOURCE to $AVICON_MOUNT_TARGET."
    echo "Please check if the device exists, is not already mounted, and you have sudo privileges."
    return
fi
echo "Successfully mounted $AVICON_SOURCE."

# Navigate to the mounted directory to find the log file
echo "Changing directory to $AVICON_MOUNT_TARGET to find log files..."
cd "$AVICON_MOUNT_TARGET" || { echo "Error: Failed to change directory to $AVICON_MOUNT_TARGET. Unmounting and exiting."; sudo umount "$AVICON_MOUNT_TARGET"; return; }

# Find the last log file matching 'fc_log_*.log' based on alphabetical sort
# Store the full path of the file to avoid issues after changing directories.
# 2>/dev/null suppresses "No such file or directory" errors from ls if no files match.
AVICON_LOG_FILE_BASENAME=$(ls -1 fc_log_*.log 2>/dev/null | sort | tail -n 1)

# Check if a log file was found
if [ -z "$AVICON_LOG_FILE_BASENAME" ]; then
    echo "Warning: No 'fc_log_*.log' files found in $AVICON_MOUNT_TARGET. Skipping copy of this specific file."
    AVICON_LOG_FILE_FULLPATH="" # Set to empty if not found
else
    AVICON_LOG_FILE_FULLPATH="$AVICON_MOUNT_TARGET/$AVICON_LOG_FILE_BASENAME"
    echo "Identified latest Avicon log file: $AVICON_LOG_FILE_FULLPATH"
fi

# Navigate back to the original directory or a neutral location before creating workspace
# This is good practice if the script might be called from various locations.
# Alternatively, you can directly navigate to WORKSPACE from anywhere.
# For simplicity, we'll directly go to WORKSPACE in the next step.

# Create the workspace directory if it doesn't exist
echo "Ensuring workspace directory exists: $WORKSPACE"
mkdir -p "$WORKSPACE" || { echo "Error: Failed to create directory $WORKSPACE"; return; }

# Get the current date in YYYYMMDD format
Date=$(date +%Y%m%d%H%M%S)
# Get the hostname
HOST_NAME=$(hostname) 

# Define the target directory for this collection run
Target_DIR="$WORKSPACE/${HOST_NAME}_${Date}"
ZIP_FILE="${Target_DIR}.zip"

# Create the target directory
echo "Creating target directory for logs: $Target_DIR"
mkdir -p "$Target_DIR" || { echo "Error: Failed to create target directory $Target_DIR"; return; }

# Copy the ROS logger directory to the target directory using rsync with progress
# -a: archive mode (preserves permissions, timestamps, etc.)
# -h: human-readable output
# --progress: displays a progress bar
# The trailing slash on ROS_LOGGER_DIR is important for rsync to copy contents, not the directory itself.
echo "Copying ROS logger directory from $ROS_LOGGER_DIR to $Target_DIR/ using rsync..."
if ! sudo rsync -ah --progress "$ROS_LOGGER_DIR"/ "$Target_DIR"; then
    echo "Error: Failed to copy ROS logger directory $ROS_LOGGER_DIR to $Target_DIR."
    echo "Please check source path and permissions."
    # Decide if this error should stop the script or allow it to continue with the next copy
    # For now, we'll let it continue to try copying the Avicon log.
fi
echo "ROS logger directory copied."

# Copy the identified Avicon log file to the target directory, if it was found, using rsync with progress
if [ -n "$AVICON_LOG_FILE_FULLPATH" ]; then
    echo "Copying Avicon log file from $AVICON_LOG_FILE_FULLPATH to $Target_DIR/ using rsync..."
    # -a: archive mode (preserves permissions, timestamps, etc.)
    # -h: human-readable output
    # --progress: displays a progress bar
    if ! sudo rsync -ah --progress "$AVICON_LOG_FILE_FULLPATH" "$Target_DIR"; then
        echo "Error: Failed to copy Avicon log file $AVICON_LOG_FILE_FULLPATH to $Target_DIR."
        echo "Please check source path and permissions."
    else
        echo "Avicon log file copied."
    fi
else
    echo "Skipping copy of Avicon log file as none was found."
fi

# --- Zipping the Target Directory ---
echo "Zipping the collected logs in $Target_DIR to $ZIP_FILE..."
# Navigate to the parent directory of Target_DIR to zip it correctly
# This ensures the zip file contains the Target_DIR itself, not just its contents at the top level.
cd "$WORKSPACE" || { echo "Error: Failed to change directory to $WORKSPACE for zipping."; exit 1; }

if [ "$USE_PV_FOR_ZIP" = "true" ]; then
    # Get the size of the directory to be zipped for pv
    # -c for bytes, -s for silent (no total), -d 0 for depth 0 (only target dir)
    ZIP_SIZE=$(sudo du -cb "$(basename "$Target_DIR")" | tail -n 1 | awk '{print $1}')
    echo "Estimated size for zipping: $(numfmt --to=iec-i --suffix=B --format="%.1f" "$ZIP_SIZE")"

    # Pipe the zip command's output through pv
    if ! zip -r - "$(basename "$Target_DIR")" | pv -s "$ZIP_SIZE" -p -t -e -r -b > "$ZIP_FILE"; then
        echo "Error: Failed to zip directory $Target_DIR with progress. Please ensure 'zip' is installed."
    else
        echo "Successfully zipped logs to $ZIP_FILE."
    fi
else
    # Fallback to standard zip if pv is not available
    if ! zip -r "$ZIP_FILE" "$(basename "$Target_DIR")"; then
        echo "Error: Failed to zip directory $Target_DIR. Please ensure 'zip' is installed."
    else
        echo "Successfully zipped logs to $ZIP_FILE."
    fi
fi

# --- Cleanup ---
echo "Log collection process completed."

# Optional: Unmount the device after copying
# It's generally good practice to unmount when done to prevent data corruption.
echo "Attempting to unmount $AVICON_MOUNT_TARGET..."
# Navigate back to a neutral directory before unmounting, e.g., home or root
# This is important if the current directory is still within the mounted path.
# cd / || { echo "Error: Failed to change to root directory before unmount."; } # Change to root to ensure unmount works

if sudo umount "$AVICON_MOUNT_TARGET"; then
    echo "Successfully unmounted $AVICON_MOUNT_TARGET."
else
    echo "Warning: Failed to unmount $AVICON_MOUNT_TARGET. You may need to unmount it manually."
    echo "This can happen if files are still open or processes are using the mount point."
fi