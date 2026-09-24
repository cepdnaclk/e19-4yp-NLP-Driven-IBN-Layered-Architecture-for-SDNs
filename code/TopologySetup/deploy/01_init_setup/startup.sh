#!/bin/bash

mkdir -p ./.startup-logs
LOG_FILE="./.startup-logs/startup_$(date +%Y-%m-%d_%H-%M-%S).log"

echo "Ensuring Docker networking is ready..."
sudo systemctl restart docker
sudo ip link set docker0 up

echo "Fetching Grafana plugins ..."
bash ./fetch_grafana_plugins.sh

echo "Running docker-compose ..."
# --build is required: the ryu service declares both `build:` and `image:`, so
# without it compose reuses whatever custom/ryu image already exists and edits
# to ryu/ibn_controller/*.py never reach the running controller (symptom:
# newly-added routes such as /ibn/ui return 404). Layers are cached, so this is
# cheap when the source has not changed.
if ! docker-compose up -d --build; then
    # docker-compose v1 cannot *recreate* a container on Docker >= 25
    # (KeyError: 'ContainerConfig'), which happens when a service definition or
    # image changed and the old containers were not removed with `make clean`.
    # Creating from scratch works, so remove this project's containers (named
    # volumes are kept) and try once more.
    echo "docker-compose up failed; removing existing containers and retrying ..."
    docker-compose rm -fs
    if ! docker-compose up -d --build; then
        echo "Failed to start docker-compose services."
        exit 1
    fi
fi

docker-compose logs -f > "$LOG_FILE" 2>&1 &
LOG_PID=$!
( docker-compose logs -f 2>&1 | head -n 30 ) &

echo "Only the first 30 log lines are shown in the terminal. To see full logs, use: tail -f $LOG_FILE"

