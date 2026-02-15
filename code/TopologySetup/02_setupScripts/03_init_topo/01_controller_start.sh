#!/bin/bash

CONTAINER_NAME="ryu"
RYU_APP_NAME="simple_switch_13"
LOG_FILE="/tmp/ryu_manager.log"

docker exec -d $CONTAINER_NAME bash -c "ryu-manager --verbose ryu.app.$RYU_APP_NAME > $LOG_FILE 2>&1"

echo "Started ryu-manager for $RYU_APP_NAME in container $CONTAINER_NAME. Logs are being saved to $LOG_FILE inside the container."