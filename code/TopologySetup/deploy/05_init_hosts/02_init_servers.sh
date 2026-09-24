#!/bin/bash

LOG_DIR="$HOME/logs"
mkdir -p "$LOG_DIR"

SERVER_YAML=".serverProfile.yaml"
# Host keys are the only unindented lines that do not start with "-"; matching
# bare '^[^[:space:]]' also picks up the "- voip: [16390,...]" service lines,
# which then word-split into phantom servers ("-", "voip", "[16390,...]").
servers=$(grep -E '^[^[:space:]-]' "$SERVER_YAML" | grep -v 'totalHosts' | sed 's/://')

for server in $servers; do
  services=$(awk -v srv="$server" '
    $0 ~ "^"srv":" {in_srv=1; next}
    in_srv && $0 ~ "^-" { print; next }
    in_srv && $0 !~ "^-|^$" { exit }
  ' "$SERVER_YAML")
  echo "Starting iperf3 services inside $server..."

  while read -r line; do
    service=$(echo "$line" | sed -n 's/- \(.*\):.*/\1/p')
    ports=$(echo "$line" | grep -o '\[.*\]' | tr -d '[]')
    IFS=',' read -ra port_array <<< "$ports"

    for port in "${port_array[@]}"; do
      echo "Starting $service server on port $port in $server"
      docker exec -d "$server" iperf3 -s -V -p "$port" > "${LOG_DIR}/${service}_iperf3_server_${port}.log" 2>&1
    done
  done <<< "$services"

done
