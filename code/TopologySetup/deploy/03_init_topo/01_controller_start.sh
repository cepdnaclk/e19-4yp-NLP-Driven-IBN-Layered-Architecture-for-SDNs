#!/bin/bash

CONTAINER_NAME="ryu"
RYU_APP_NAME="ibn_controller.ibn_app"
LOG_FILE="/tmp/ryu_manager.log"

# Ensure ibn_controller is available in site-packages (where ryu-manager resolves modules).
# -T copies the directory's contents: a plain `cp -r` onto an existing directory
# nests a second ibn_controller/ inside it and leaves the outer, imported copy stale.
docker exec $CONTAINER_NAME bash -c "cp -rT /opt/ryu/ryu/app/ibn_controller /usr/local/lib/python3.9/site-packages/ryu/app/ibn_controller 2>/dev/null"

# ryu.topology.switches + --observe-links provide switch/link/host discovery (LLDP)
# for the /ibn/topology endpoint behind the Grafana topology dashboard.
docker exec -d $CONTAINER_NAME bash -c "ryu-manager --verbose --observe-links --ofp-tcp-listen-port 6653 --wsapi-port 8080 ryu.topology.switches ryu.app.$RYU_APP_NAME > $LOG_FILE 2>&1"

# Register the controller's /metrics with Prometheus (file_sd, see prometheus.yml)
RYU_IP=$(docker inspect -f '{{range.NetworkSettings.Networks}}{{.IPAddress}}{{end}}' $CONTAINER_NAME)
TARGETS_DIR="../01_init_setup/.configs/targets"
if [[ -n "$RYU_IP" ]]; then
    mkdir -p "$TARGETS_DIR"
    echo "[{\"targets\": [\"$RYU_IP:8080\"], \"labels\": {\"component\": \"controller\"}}]" > "$TARGETS_DIR/ibn-controller.json"
fi

echo "Started ryu-manager for $RYU_APP_NAME in container $CONTAINER_NAME. Logs are being saved to $LOG_FILE inside the container."
