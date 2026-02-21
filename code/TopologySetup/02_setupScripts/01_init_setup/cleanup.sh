#!/bin/bash

mkdir -p ./.cleanup-logs
LOG_FILE="./.cleanup-logs/cleanup_$(date +%Y-%m-%d_%H-%M-%S).log"

echo "This will stop and remove ALL Docker containers, including Containernet and ONOS-related networks and volumes."
read -p "Are you sure you want to continue? [Y/n] " confirm

confirm=${confirm,,} # Convert input to lowercase
if [[ "$confirm" != "y" && "$confirm" != "yes" && "$confirm" != "" ]]; then
    echo "Cleanup aborted by user."
    exit 1
fi

echo "Logging cleanup process to $LOG_FILE"
{
	echo "Cleaning the related tmux sessions"
	tmux kill-session -t topo_cli
	
  echo "Stopping and removing containers, networks, and volumes..."
  docker-compose down
  docker-compose down -v
  container_names=$(grep 'container_name:' docker-compose.yaml | awk '{print $2}')
  for cname in $container_names; do
    if [ ! -z "$cname" ]; then
      echo "Force removing container: $cname"
      docker rm -f "$cname" 2>/dev/null || true
    fi
  done

  echo "Removing all containernet host containers..."
  mn_containers=$(docker ps -aq --filter "name=^mn\\.")
  for mn_cname in $mn_containers; do
    if [ ! -z "$mn_cname" ]; then
      echo "Force removing container: $mn_cname"
      docker rm -f "$mn_cname" 2>/dev/null || true
    fi
  done

  echo "Docker cluster cleanup completed."
} 2>&1 | tee "$LOG_FILE"

echo "Cleanup log saved to $LOG_FILE"