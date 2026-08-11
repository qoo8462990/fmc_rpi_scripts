#!/bin/bash
set -euo pipefail

SERVICE_NAME="lr-wifi-logger.service"

echo "=== lr-wifi-logger service stop ==="
systemctl stop "${SERVICE_NAME}"
systemctl disable "${SERVICE_NAME}"
echo "Status: $(systemctl is-active "${SERVICE_NAME}" || true)"
echo "=== stop complete ==="
