#!/bin/bash

CONTAINER_NAME="prometheus"
NETWORK_NAME="bridge"

PROM_IP=$(docker network inspect "$NETWORK_NAME" \
  | jq -r --arg NAME "$CONTAINER_NAME" \
  '.[]?.Containers[] | select(.Name == $NAME) | .IPv4Address' \
  | cut -d'/' -f1)

if [[ -z "$PROM_IP" ]]; then
  echo "Could not find IP for container '$CONTAINER_NAME'."
  exit 1
fi

echo "Found Prometheus IP: $PROM_IP"

# Update prometheus-agent.yml
AGENT_FILE=".topo/host/prometheus-agent.yml"
if [[ -f "$AGENT_FILE" ]]; then
  sed -i "s|://prometheus:|://$PROM_IP:|g" "$AGENT_FILE"
  echo "Updated $AGENT_FILE"
else
  echo "Warning: $AGENT_FILE not found, skipping."
fi

# Update datasources config
DS_FILE="../01_init_setup/.configs/datasources/prometheus.yml"
if [[ -f "$DS_FILE" ]]; then
  sed -i "s|://prometheus:|://$PROM_IP:|g" "$DS_FILE"
  echo "Updated $DS_FILE"
else
  echo "Warning: $DS_FILE not found, skipping."
fi

echo "Prometheus server IP updated to $PROM_IP"
