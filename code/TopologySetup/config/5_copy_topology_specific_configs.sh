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

# Locate the folder that starts with given topology number
FOLDER=$(ls -d ${1}_*/ 2>/dev/null | head -n 1)
if [[ -z "$FOLDER" ]]; then
  echo "Folder starting with ${1}_ not found."
  exit 1
fi
echo "Using source folder: $FOLDER"

DEST_ROOT="../deploy"
topofile=$(echo "${FOLDER}"/topo*.py)

# Create destination directories
mkdir -p "${DEST_ROOT}/01_init_setup/.configs/datasources"
mkdir -p "${DEST_ROOT}/02_init_deps/.topo/host"
mkdir -p "${DEST_ROOT}/05_init_hosts"
mkdir -p "${DEST_ROOT}/06_init_dashboards/.dashboards"
mkdir -p "../traffic"

# Copy prometheus server config
cp "${FOLDER}/__prom/prometheus.yml" "${DEST_ROOT}/01_init_setup/.configs/prometheus.yml"

# Copy Grafana datasources config
cp "./common/prometheus/datasources.yml" "${DEST_ROOT}/01_init_setup/.configs/datasources/prometheus.yml"

# Copy topology
rm -f "${DEST_ROOT}/02_init_deps/.topo"/topo*.py 2>/dev/null
cp "$topofile" "${DEST_ROOT}/02_init_deps/.topo/$(basename "$topofile")"

# Copy host configs
cp -r "./common/host/"* "${DEST_ROOT}/02_init_deps/.topo/host/"
cp "${FOLDER}/__prom/prometheus-agent.yml" "${DEST_ROOT}/02_init_deps/.topo/host/prometheus-agent.yml"

# Move serverProfile.yaml and clientTrafficProfile.yaml
mv "${FOLDER}/__serverProfile.yaml" "${DEST_ROOT}/05_init_hosts/.serverProfile.yaml"
mv "${FOLDER}/__clientTrafficProfile.yaml" "../traffic/.clientTrafficProfile.yaml"

# Copy grafana dashboards & configs
find "${DEST_ROOT}/06_init_dashboards/.dashboards/" -maxdepth 1 -type f -name 'd*.json' -exec rm -f {} \;
cp -r "${FOLDER}/__dashboards/"* "${DEST_ROOT}/06_init_dashboards/.dashboards/" # active dashboards
find "./common/dashboards/" -maxdepth 1 -type f -exec cp {} "${DEST_ROOT}/06_init_dashboards/.dashboards/" \; # passive dashboards
cp "./common/grafana_admin_config.json" "${DEST_ROOT}/06_init_dashboards/.grafana_config.json"
# Topology dashboard: imported separately by 03_import_topology_dashboard.sh, which
# fills in the live Ryu URL, so it is kept out of .dashboards/
cp "./common/dashboards/templates/topology_dashboard.json" "${DEST_ROOT}/06_init_dashboards/.topology_dashboard.json"

# remove temporary files
rm "${FOLDER}/__hostIpMapping.txt"
rm -rf "${FOLDER}/__dashboards/"
rm -rf "${FOLDER}/__prom/"

echo "All files copied successfully from $FOLDER."
