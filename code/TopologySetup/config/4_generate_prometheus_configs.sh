#!/bin/bash

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <topology-id>"
  exit 1
fi

# Validate topology ID exists
mapfile -t valid_ids < <(find . -maxdepth 1 -type d -name '[0-9]*_*' -printf '%f\n' | sed 's/_.*$//' | sort -n)
if [[ ${#valid_ids[@]} -eq 0 ]]; then
  echo "No topology folders found."
  exit 1
fi

valid=false
for id in "${valid_ids[@]}"; do
  if [[ "$1" == "$id" ]]; then
    valid=true
    break
  fi
done

if [[ "$valid" == false ]]; then
  echo "Invalid topology ID: $1. Available: ${valid_ids[*]}"
  exit 1
fi

FOLDER=$(find . -maxdepth 1 -type d -name "${1}_*" | sort | head -n 1)
if [[ -z "$FOLDER" ]]; then
  echo "Folder starting with ${1}_ not found."
  exit 1
fi

cd "$FOLDER" || exit 1

# Find the topology python file
PYFILE=$(find . -maxdepth 1 -name 'topo*.py' | head -n 1)
if [[ -z "$PYFILE" ]]; then
  echo "No topo*.py file found in $FOLDER."
  exit 1
fi

# Extract host names and IPs from net.addDocker lines
mapfile -t hosts < <(grep "net.addDocker" "$PYFILE" | \
  sed -nE "s/.*'([^']+)'.*ip='([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)\/[0-9]+'.*/\1/p")

mapfile -t ips < <(grep "net.addDocker" "$PYFILE" | \
  sed -nE "s/.*ip='([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)\/[0-9]+'.*/\1/p")

if [[ ${#ips[@]} -eq 0 ]]; then
  echo "No IPs found in $PYFILE."
  exit 1
fi

# Create __prom directory
rm -rf "./__prom"
mkdir -p "./__prom"

# --- Generate prometheus-agent.yml ---
cp "../common/prometheus/prometheus-agent.yml" "./__prom/prometheus-agent.yml"

# Build targets block for agent
agent_targets=""
for ip in "${ips[@]}"; do
  agent_targets+="          - $ip\n"
done
agent_targets="${agent_targets%\\n}"

# Pass the "\n" escapes through to sed and let it expand them in the
# replacement. Expanding them here (echo -e) puts raw newlines inside the
# s||| command and sed aborts with "unterminated `s' command".
sed -i "s|          - x.x.x.x|$agent_targets|" "./__prom/prometheus-agent.yml"

echo "Generated prometheus-agent.yml with ${#ips[@]} targets"

# --- Generate prometheus.yml ---
PROM_FILE="./__prom/prometheus.yml"
cp "../common/prometheus/prometheus.yml" "$PROM_FILE"

# Get docker bridge subnet
DOCKER_IP_BASE=$(docker network inspect bridge | jq -r '.[0].IPAM.Config[0].Subnet' | cut -d'.' -f1-3)
if [[ -z "$DOCKER_IP_BASE" ]]; then
  echo "Could not determine Docker bridge subnet."
  exit 1
fi
DOCKER_IP_START=5 # first 4 IPs are used by the 4 initial containers in the docker-compose

# Append passive metrics section
{
  echo ""
  echo "  - job_name: 'hosts-passive-metrics'"
  echo "    static_configs:"
  for i in "${!hosts[@]}"; do
    docker_ip="${DOCKER_IP_BASE}.$((DOCKER_IP_START + i))"
    echo "      - targets: ['${docker_ip}:8000']"
    echo "        labels:"
    echo "          alias: ${hosts[$i]}"
  done
} >> "$PROM_FILE"

# Append active metrics section (one job per host)
for i in "${!hosts[@]}"; do
  docker_ip="${DOCKER_IP_BASE}.$((DOCKER_IP_START + i))"
  {
    echo ""
    echo "  - job_name: '${hosts[$i]}-active-metrics'"
    echo "    metrics_path: /probe"
    echo "    params:"
    echo "      module: [icmp]"
    echo "    static_configs:"
    echo "      - targets:"
    for ip in "${ips[@]}"; do
      echo "          - $ip"
    done
    echo "    relabel_configs:"
    echo "      - source_labels: [__address__]"
    echo "        target_label: __param_target"
    echo "      - source_labels: [__param_target]"
    echo "        target_label: instance"
    echo "      - target_label: __address__"
    echo "        replacement: ${docker_ip}:9115"
  } >> "$PROM_FILE"
done

echo "Generated prometheus.yml with ${#hosts[@]} hosts in $FOLDER/__prom/"
