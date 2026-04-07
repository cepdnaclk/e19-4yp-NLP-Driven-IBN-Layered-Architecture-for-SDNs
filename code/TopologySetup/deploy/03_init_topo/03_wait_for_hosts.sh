#!/bin/bash

echo "Waiting for topology containers to be created..."

MAX_WAIT=120  # 2 minutes timeout
WAIT_INTERVAL=5
elapsed=0

while [ $elapsed -lt $MAX_WAIT ]; do
    # Check if all mn.d* containers exist
    container_count=$(docker ps --format '{{.Names}}' | grep -c '^mn\.d')

    if [ "$container_count" -gt 0 ]; then
        echo "✓ Found $container_count host containers"

        # Wait a bit more to ensure they're fully initialized
        sleep 3

        # Verify they're all running
        running_count=$(docker ps --filter "status=running" --format '{{.Names}}' | grep -c '^mn\.d')
        if [ "$running_count" -eq "$container_count" ]; then
            echo "✓ All $running_count host containers are running"
            exit 0
        fi
    fi

    echo "  Waiting for host containers... (${elapsed}s elapsed)"
    sleep $WAIT_INTERVAL
    elapsed=$((elapsed + WAIT_INTERVAL))
done

echo "✗ Timeout: Host containers did not start within ${MAX_WAIT} seconds"
echo "  Check the topology with: tmux attach -t topo_cli"
exit 1
