#!/bin/bash

echo "Waiting for topology containers to be created..."

MAX_WAIT=120  # 2 minutes timeout
WAIT_INTERVAL=5
elapsed=0

count_running_hosts() {
    docker ps --filter "status=running" --format '{{.Names}}' | grep -c '^mn\.d'
}

# Derive the expected host count from the topology script that 02_topo_start.sh
# just launched, so a partially-built topology is reported as a failure instead
# of being waved through as soon as one container appears.
TOPO_FILE=$(find ../02_init_deps/.topo -maxdepth 1 -name 'topo*.py' | sort | head -n 1)
if [ -z "$TOPO_FILE" ]; then
    echo "✗ No topo*.py found in ../02_init_deps/.topo — cannot determine expected host count"
    exit 1
fi

expected_count=$(grep -c '^[^#]*net\.addDocker' "$TOPO_FILE")
if [ "$expected_count" -eq 0 ]; then
    echo "✗ No net.addDocker() hosts found in $(basename "$TOPO_FILE")"
    exit 1
fi

echo "Expecting $expected_count host containers (from $(basename "$TOPO_FILE"))"

while [ $elapsed -lt $MAX_WAIT ]; do
    running_count=$(count_running_hosts)

    if [ "$running_count" -eq "$expected_count" ]; then
        echo "✓ Found $running_count/$expected_count host containers"

        # Wait a bit more to ensure they're fully initialized, then re-check
        # in case the topology script is still mid-teardown or mid-build.
        sleep 3

        running_count=$(count_running_hosts)
        if [ "$running_count" -eq "$expected_count" ]; then
            echo "✓ All $expected_count host containers are running"
            exit 0
        fi
    fi

    echo "  Waiting for host containers... ($running_count/$expected_count up, ${elapsed}s elapsed)"
    sleep $WAIT_INTERVAL
    elapsed=$((elapsed + WAIT_INTERVAL))
done

running_count=$(count_running_hosts)
echo "✗ Timeout: only $running_count/$expected_count host containers are running after ${MAX_WAIT}s"
echo "  The topology is INCOMPLETE — later stages will silently misconfigure."
echo "  Check the topology with: tmux attach -t topo_cli"
exit 1
