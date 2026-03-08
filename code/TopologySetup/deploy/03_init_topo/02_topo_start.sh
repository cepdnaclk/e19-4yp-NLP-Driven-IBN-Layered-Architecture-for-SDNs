#!/bin/bash

SESSION_NAME="topo_cli"
CONTAINER_NAME="containernet"
TOPO_DIR="/root/topo"
PYTHON_SCRIPT=$(docker exec "$CONTAINER_NAME" bash -c "ls $TOPO_DIR/topo*.py 2>/dev/null | head -n 1")

if [ -z "$PYTHON_SCRIPT" ]; then
    echo "No Python file starting with 'topo' found in $TOPO_DIR"
    exit 1
fi

tmux new-session -d -s "$SESSION_NAME" "
# Execute inside container
docker exec -it $CONTAINER_NAME bash -c '
cd $TOPO_DIR && sudo mn -c && sudo python3 $(basename $PYTHON_SCRIPT)
'
"

echo "tmux session '$SESSION_NAME' started."
echo "Attach with: tmux attach -t $SESSION_NAME"
echo "Kill tmux session with: tmux kill-session -t $SESSION_NAME"