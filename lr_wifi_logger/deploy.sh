#!/bin/bash
set -euo pipefail

# deploy.sh — Install lr-wifi-logger systemd service on RB5
#
# Run this ON THE RB5 from /home/avilon/fmc_rpi_scripts/lr_wifi_logger/
#
# Usage:
#   ./deploy.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_NAME="lr-wifi-logger.service"

echo "=== lr-wifi-logger service deploy ==="

echo "[1/1] Installing ${SERVICE_NAME}..."
cp "${SCRIPT_DIR}/${SERVICE_NAME}" /lib/systemd/system/
systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"
echo "Status: $(systemctl is-active "${SERVICE_NAME}")"

echo ""
echo "=== deploy complete ==="
