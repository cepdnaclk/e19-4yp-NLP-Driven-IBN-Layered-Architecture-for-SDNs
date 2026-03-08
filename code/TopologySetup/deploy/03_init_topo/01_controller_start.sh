#!/bin/bash

CONTAINER_NAME="ryu"
RYU_APP_NAME="ibn_controller.ibn_app"
LOG_FILE="/tmp/ryu_manager.log"

# Ensure ibn_controller is available in site-packages (where ryu-manager resolves modules)
docker exec $CONTAINER_NAME bash -c "cp -r /opt/ryu/ryu/app/ibn_controller /usr/local/lib/python3.9/site-packages/ryu/app/ibn_controller 2>/dev/null"

docker exec -d $CONTAINER_NAME bash -c "ryu-manager --verbose --ofp-tcp-listen-port 6653 --wsapi-port 8080 ryu.app.$RYU_APP_NAME > $LOG_FILE 2>&1"

echo "Started ryu-manager for $RYU_APP_NAME in container $CONTAINER_NAME. Logs are being saved to $LOG_FILE inside the container."