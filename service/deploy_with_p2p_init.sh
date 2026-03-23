#Wrapper script;Update service entry point.

# Use BASH_SOURCE[0] instead of $0 because the update service runs this script
# via 'source', which makes $0 resolve to /bin/bash instead of the script path.
SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
cd "$SCRIPT_DIR/.."

.pyenv/bin/python fmu_init.py -i p2p

service/deploy.sh
