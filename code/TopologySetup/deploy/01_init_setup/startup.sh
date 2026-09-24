#!/bin/bash

mkdir -p ./.startup-logs
LOG_FILE="./.startup-logs/startup_$(date +%Y-%m-%d_%H-%M-%S).log"

echo "Ensuring Docker networking is ready..."
sudo systemctl restart docker
sudo ip link set docker0 up

echo "Running docker-compose ..."
# --build is required: the ryu service declares both `build:` and `image:`, so
# without it compose reuses whatever custom/ryu image already exists and edits
# to ryu/ibn_controller/*.py never reach the running controller (symptom:
# newly-added routes such as /ibn/ui return 404). Layers are cached, so this is
# cheap when the source has not changed.
docker-compose up -d --build

if [ $? -ne 0 ]; then
    echo "Failed to start docker-compose services."
    exit 1
fi

docker-compose logs -f > "$LOG_FILE" 2>&1 &
LOG_PID=$!
( docker-compose logs -f 2>&1 | head -n 30 ) &

echo "Only the first 30 log lines are shown in the terminal. To see full logs, use: tail -f $LOG_FILE"

