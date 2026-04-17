#Wrapper script;Update service entry point.

# Use BASH_SOURCE[0] instead of $0 because the update service runs this script
# via 'source', which makes $0 resolve to /bin/bash instead of the script path.
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "$SCRIPT_DIR/.."

.pyenv/bin/python fmu_init.py -i p2p

service/deploy.sh

echo "[p2p] deploy lr405-sap (broadcaster on LR405 :8586)..."
bash "$SCRIPT_DIR/../lr405-sap-deploy/deploy.sh" \
    || { echo "[p2p] lr405-sap deploy FAILED — aborting p2p deploy"; return 1 2>/dev/null || exit 1; }

echo "[p2p] deploy lr_wifi_logger (RB5-side consumer)..."
sudo bash "$SCRIPT_DIR/../lr_wifi_logger/deploy.sh" \
    || { echo "[p2p] lr_wifi_logger deploy FAILED — aborting p2p deploy"; return 1 2>/dev/null || exit 1; }
