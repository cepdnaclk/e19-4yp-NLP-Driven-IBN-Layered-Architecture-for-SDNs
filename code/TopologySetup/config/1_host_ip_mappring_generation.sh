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

FOLDER=$(ls -d ${1}_*/ 2>/dev/null | head -n 1)
if [[ -z "$FOLDER" ]]; then
  echo "Folder starting with ${1}_ not found."
  exit 1
fi

cd "$FOLDER" || exit 1

# Find the python file
PYFILE=$(ls topo*.py 2>/dev/null | head -n 1)
if [[ -z "$PYFILE" ]]; then
  echo "No Python file starting with topo- found."
  exit 1
fi

# Extract hostname and clean IP (remove CIDR suffix) and write to hostIpMapping.txt
grep "net.addDocker" "$PYFILE" | \
  sed -nE "s/.*'([^']+)'.*ip='([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)\/[0-9]+'.*/mn.\1,\2/p" \
  > __hostIpMapping.txt

echo "Host-IP mapping written to $FOLDER/__hostIpMapping.txt"
