#!/bin/bash

TEMPLATE_FILE="../common/dashboards/templates/generic_active_dashboard.json"
MAPPING_FILE="__hostIpMapping.txt"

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

FOLDER=$(ls -d ${1}_*/ 2>/dev/null | head -n 1)
if [[ -z "$FOLDER" ]]; then
  echo "Folder starting with ${1}_ not found."
  exit 1
fi

cd "$FOLDER" || exit 1

# Check if files exist
if [[ ! -f "$TEMPLATE_FILE" ]]; then
  echo "Template file '$TEMPLATE_FILE' not found."
  exit 1
fi
if [[ ! -f "$MAPPING_FILE" ]]; then
  echo "Mapping file '$MAPPING_FILE' not found."
  exit 1
fi

rm -rf "./__dashboards"
mkdir -p "./__dashboards"

# Process each line in the mapping file
while IFS=',' read -r host ip; do
  if [[ "$host" =~ mn\.d([0-9]+) ]]; then
    i="${BASH_REMATCH[1]}"
    output_file="d${i}.json"
    sed "s/{{i}}/$i/g" "$TEMPLATE_FILE" > "./__dashboards/$output_file"
    echo "Created $output_file for $host ($ip)"
  fi
done < "$MAPPING_FILE"
