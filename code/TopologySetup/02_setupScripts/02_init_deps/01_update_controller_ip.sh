#!/bin/bash

TOPO_FILE=$(find ./.topo -maxdepth 1 -name 'topo*.py' | head -n 1)
if [[ -z "$TOPO_FILE" ]]; then
  echo "No topo*.py file found in ./.topo"
  exit 1
fi

NEW_IP=$(docker inspect -f '{{range.NetworkSettings.Networks}}{{.IPAddress}}{{end}}' ryu)
if [[ -z "$NEW_IP" ]]; then
  echo "Could not extract Ryu controller IP."
  exit 1
fi

echo "ℹFound controller IP: $NEW_IP"
echo "Updating IP in file: $TOPO_FILE"

sed -i -E "s/(RemoteController\(name,ip=')([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)('\))/\1$NEW_IP\3/" "$TOPO_FILE"

echo "Controller IP updated to $NEW_IP in $TOPO_FILE"
