#!/bin/bash

mkdir -p ./.startup-logs
LOG_FILE="./.startup-logs/startup_$(date +%Y-%m-%d_%H-%M-%S).log"

echo "Ensuring Docker networking is ready..."
sudo systemctl restart docker
sudo ip link set docker0 up

echo "Running docker-compose ..."
docker-compose up -d

if [ $? -ne 0 ]; then
    echo "Failed to start docker-compose services."
    exit 1
fi

docker-compose logs -f > "$LOG_FILE" 2>&1 &
LOG_PID=$!
( docker-compose logs -f 2>&1 | head -n 30 ) &

echo "Only the first 30 log lines are shown in the terminal. To see full logs, use: tail -f $LOG_FILE"

