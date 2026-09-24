#!/bin/bash

set -e

# Discover available topologies
mapfile -t topo_dirs < <(find ../config -maxdepth 1 -type d -name '[0-9]*_*' | sort)
if [[ ${#topo_dirs[@]} -eq 0 ]]; then
  echo "[✘] No topology folders found in ../config"
  exit 1
fi

# Extract topology IDs and names
topo_ids=()
topo_names=()
for dir in "${topo_dirs[@]}"; do
  basename=$(basename "$dir")
  id="${basename%%_*}"
  name="${basename#*_}"
  topo_ids+=("$id")
  topo_names+=("$name")
done

# Display available topologies
echo "Available topologies:"
for i in "${!topo_ids[@]}"; do
  echo "  ${topo_ids[$i]}: ${topo_names[$i]}"
done

# Build validation regex from available IDs
valid_ids_regex="^($(IFS=\|; echo "${topo_ids[*]}"))$"

read -r -p "Enter a topology ID ($(IFS=', '; echo "${topo_ids[*]}")) for initialization, or 'c' for cleanup: " x
if [[ "$x" == "c" || "$x" == "C" ]]; then
  echo "[!] Running cleanup script..."
  cd 01_init_setup || { echo "[✘] Cleanup folder not found."; exit 1; }
  bash cleanup.sh
  exit 0
fi
if [[ ! "$x" =~ $valid_ids_regex ]]; then
  echo "[✘] Invalid input: $x. Must be one of: ${topo_ids[*]}, or 'c'."
  exit 1
fi

clear
echo "==============================================="
echo " Preparing for Initialization of Topology: $x"
echo "==============================================="
sleep 1

# Load topology-specific configurations
echo "[*] Switching to ../config..."
cd ../config || { echo "[✘] Directory not found."; exit 1; }
echo "[*] Running topology-specific config scripts with argument '$x'..."

for script in $(find . -maxdepth 1 -type f -name '[0-9]*_*.sh' | sort); do
  script=${script#./}
  echo "Running $script with arg '$x'..."
  bash "$script" "$x"
done

echo "========================================="
echo "  Preparation Complete for Topology: $x "
echo "         Starting Initialization...      "
echo "========================================="
cd ../deploy || { echo "[✘] Directory not found."; exit 1; }
sleep 1

logfile=".init_all.log"
true > "$logfile"

# Every script below is piped through `tee`, so the pipeline's exit status is
# tee's (always 0) and `set -e` never sees a failure — that is how a 1-of-5-host
# topology previously reached "executed successfully". Read PIPESTATUS instead:
# warn on any nonzero exit, and hard-stop for the scripts listed here, whose
# failure means every later stage would only misconfigure things in silence.
CRITICAL_SCRIPTS=("03_wait_for_hosts.sh")

for dir in $(find . -maxdepth 1 -type d -name '[0-9][0-9]_*' | sort); do
  echo "=======================================" | tee -a "$logfile"
  echo "Processing directory: $dir" | tee -a "$logfile"
  echo "=======================================" | tee -a "$logfile"

  # Run startup.sh if it exists
  if [[ -f "$dir/startup.sh" ]]; then
    echo "→ Running startup.sh in $dir" | tee -a "$logfile"
    (cd "$dir" && bash startup.sh) 2>&1 | tee -a "$logfile"
    echo "Finished startup.sh in $dir" | tee -a "$logfile"
  fi

  # Run all numbered .sh scripts in the directory (sorted)
  for script in $(find "$dir" -maxdepth 1 -name '[0-9][0-9]_*.sh' | sort); do
    script_name=$(basename "$script")
    echo "Running $script_name in $dir" | tee -a "$logfile"
    (cd "$dir" && bash "$script_name") 2>&1 | tee -a "$logfile"
    status=${PIPESTATUS[0]}

    if [[ $status -ne 0 ]]; then
      echo "[!] $script_name exited with status $status" | tee -a "$logfile"
      for critical in "${CRITICAL_SCRIPTS[@]}"; do
        if [[ "$script_name" == "$critical" ]]; then
          echo "[✘] $script_name is required. Stopping before the later stages" | tee -a "$logfile"
          echo "    misconfigure a half-built deployment." | tee -a "$logfile"
          echo "    Inspect the topology with: tmux attach -t topo_cli" | tee -a "$logfile"
          exit 1
        fi
      done
    fi

    echo "Finished $script_name in $dir" | tee -a "$logfile"
    echo "------------------------" | tee -a "$logfile"
  done

  next_dir=$(find . -maxdepth 1 -type d -name '[0-9][0-9]_*' | sort | awk -v d="${dir%/}" 'found { print; exit } $0 == d { found=1 }')

  if [[ -n "$next_dir" ]]; then
    read -r -p "Do you want to proceed to the next stage: $next_dir? (Y/n/s): " ans
    ans=${ans:-Y}
    if [[ "$ans" == [Ss] ]]; then
      echo "Skipping $next_dir"
      continue
    elif [[ "$ans" != [Yy] ]]; then
      echo "Stopping execution by user choice."
      exit 0
    fi
  else
    echo "No more directories to process."
    break
  fi
done

echo ""
echo "=============================================================="
echo "  All initialization scripts have been executed successfully! "
echo "             Logs have been saved to: $logfile                "
echo "         Topology setup is now complete and deployed.         "
echo "=============================================================="
echo ""
