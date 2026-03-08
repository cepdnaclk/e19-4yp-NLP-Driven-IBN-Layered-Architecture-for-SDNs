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

SERVER_CONFIG="serverHostConfig.yaml"
CLIENT_CONFIG="clientHostConfig.yaml"
IP_MAPPING="__hostIpMapping.txt"
TOS_MAPPING="../common/qosProfile.yaml"

# Check required files and yq
for f in "$SERVER_CONFIG" "$CLIENT_CONFIG" "$IP_MAPPING" "$TOS_MAPPING"; do
  if [[ ! -f "$f" ]]; then
    echo "Missing required file: $f"
    exit 1
  fi
done
if ! command -v yq &>/dev/null; then
  echo "yq is required but not installed."
  exit 1
fi

# Declare associative arrays
declare -A server_services

# Define base ports
declare -A base_ports=(
  [http]=80
  [ssh]=220
  [voip]=16390
  [video]=5004
  [db]=3306
  [mail]=25
  [ftp]=20
)

# Read client config and count number of clients per service
declare -A service_client_counts
for host in $(yq 'keys | .[]' "$CLIENT_CONFIG"); do
  for service in $(yq ".[\"$host\"][]" "$CLIENT_CONFIG" 2>/dev/null); do
    ((service_client_counts[$service]++))
  done
done

# Read server config and store services per server
for host in $(yq 'keys | .[]' "$SERVER_CONFIG"); do
  for service in $(yq ".[\"$host\"][]" "$SERVER_CONFIG" 2>/dev/null); do
    server_services[$host]+="$service "
  done
done

# Generate serverProfile.yaml
echo "Generating __serverProfile.yaml..."
true > __serverProfile.yaml
declare -A port_alloc_pointer

for server in "${!server_services[@]}"; do
  echo "$server:" >> __serverProfile.yaml
  for service in ${server_services[$server]}; do
    base=${base_ports[$service]}
    count=${service_client_counts[$service]:-0}
    read -ra ports <<< "$base"
    for ((i=1; i<=count; i++)); do
      ports+=("$((base+i))")
    done
    port_alloc_pointer["$server,$service"]="${ports[*]}"
    if [[ -n "$service" ]]; then
      printf -- "- %s: [%s]\n" "$service" "$(IFS=,; echo "${ports[*]}")" >> __serverProfile.yaml
    fi
  done
done

# Count total hosts in server config
total_hosts=$(yq 'keys | length' "$SERVER_CONFIG")
echo "totalHosts: $total_hosts" >> __serverProfile.yaml

# Read IP mapping into associative array
declare -A ip_map
while IFS=',' read -r host ip; do
  ip_map[$(echo "$host" | xargs)]="$(echo "$ip" | xargs)"
done < "$IP_MAPPING"

# Read TOS mapping into associative arrays
declare -A tos_map duration_map bandwidth_map proto_map

for service in $(yq 'keys | .[]' "$TOS_MAPPING"); do
  tos_map[$service]=$(yq ".$service.tos" "$TOS_MAPPING")
  duration_map[$service]=$(yq ".$service.duration" "$TOS_MAPPING")
  bandwidth_map[$service]=$(yq ".$service.bandwidth" "$TOS_MAPPING")
  proto_map[$service]=$(yq ".$service.protocol" "$TOS_MAPPING")
done

# Generate clientTrafficProfile.yaml
echo "Generating __clientTrafficProfile.yaml..."
true > __clientTrafficProfile.yaml

for client in $(yq 'keys | .[]' "$CLIENT_CONFIG"); do
  echo "$client:" >> __clientTrafficProfile.yaml
  for service in $(yq ".[\"$client\"][]" "$CLIENT_CONFIG" 2>/dev/null); do
    # Find matching server
    for server in "${!server_services[@]}"; do
      if [[ " ${server_services[$server]} " =~ \ $service\  ]]; then
        ip="${ip_map[$server]}"
        read -ra ports <<< "${port_alloc_pointer["$server,$service"]}"
        default=${ports[0]}
        assigned=${ports[-1]}
        # remove used port from list
        port_alloc_pointer["$server,$service"]="${ports[*]:0:${#ports[@]}-1}"

        tos=${tos_map[$service]}
        duration=${duration_map[$service]}
        bandwidth=${bandwidth_map[$service]}
        proto=${proto_map[$service]}
        [[ "$proto" == "udp" ]] && udp="true" || udp="false"

        {
          echo "- server-ip: $ip"
          echo "  server-port: [$default, $assigned]"
          echo "  tos: $tos"
          echo "  duration: $duration"
          echo "  bandwidth: \"$bandwidth\""
          echo "  udp: $udp"
        } >> __clientTrafficProfile.yaml
        break
      fi
    done
  done
done

echo "All the Server and Client Profiles are ready now"
