#Wrapper script;Update service entry point.

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
cd "$SCRIPT_DIR/.."

.pyenv/bin/python fmu_init.py -i p2p

service/deploy.sh
