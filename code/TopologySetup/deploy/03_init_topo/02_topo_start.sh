#!/bin/bash

SESSION_NAME="topo_cli"
CONTAINER_NAME="containernet"
TOPO_DIR="/root/topo"
PYTHON_SCRIPT=$(docker exec "$CONTAINER_NAME" bash -c "ls $TOPO_DIR/topo*.py 2>/dev/null | head -n 1")

if [ -z "$PYTHON_SCRIPT" ]; then
    echo "No Python file starting with 'topo' found in $TOPO_DIR"
    exit 1
fi

# containernet starts each host's shell by shelling out to the `docker` CLI, and
# the CLI bundled in the image is too old for a modern daemon unless
# DOCKER_API_VERSION is set (docker-compose sets it on the container). But sudo
# runs with `Defaults env_reset`, which drops that variable — the CLI is then
# rejected and net.addDocker() hangs forever waiting for a shell prompt. Re-inject
# it via `sudo env`, which works regardless of the sudoers env policy.
API_VERSION=$(docker exec "$CONTAINER_NAME" printenv DOCKER_API_VERSION 2>/dev/null | tr -d '\r\n')
if [ -n "$API_VERSION" ]; then
    SUDO="sudo env DOCKER_API_VERSION=$API_VERSION"
else
    SUDO="sudo"
fi

tmux new-session -d -s "$SESSION_NAME" "
# Execute inside container
docker exec -it $CONTAINER_NAME bash -c '
cd $TOPO_DIR && $SUDO mn -c && $SUDO python3 $(basename $PYTHON_SCRIPT)
'
"

echo "tmux session '$SESSION_NAME' started."
echo "Attach with: tmux attach -t $SESSION_NAME"
echo "Kill tmux session with: tmux kill-session -t $SESSION_NAME"