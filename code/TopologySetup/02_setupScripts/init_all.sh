#!/bin/bash

set -e

read -r -p "Enter a topology ID (allowed: 1, 2, 3) for initialization, or 'c' for cleanup existing topologies: " x
if [[ "$x" == "c" || "$x" == "C" ]]; then
  echo "[!] Running cleanup script..."
  cd 01_init_setup || { echo "[✘] Cleanup folder not found."; exit 1; }
  bash cleanup.sh
  exit 0
fi
if [[ ! "$x" =~ ^[1-3]$ ]]; then
  echo "[✘] Invalid input: $x. Must be 1, 2, 3, or 'c'."
  exit 1
fi

clear
echo "==============================================="
echo " Preparing for Initialization of Topology: $x"
echo "==============================================="
sleep 1

# Load topology-specific configurations
echo "[*] Switching to ../01_topologySpecificConfigs..."
cd ../01_topologySpecificConfigs || { echo "[✘] Directory not found."; exit 1; }
echo "[*] Running topology-specific config scripts with argument '$x'..."

for script in $(find . -maxdepth 1 -type f -name '[0-9][0-9]_*.sh' | sort); do
  script=${script#./}
  echo "→ Running $script with arg '$x'..."
  bash "$script" "$x"
done

echo "========================================="
echo "  Preparation Complete for Topology: $x "
echo "         Starting Initialization...      "
echo "========================================="
cd ../02_setupScripts || { echo "[✘] Directory not found."; exit 1; }
sleep 1

logfile="init_all.log"
true > "$logfile"

for dir in $(find . -maxdepth 1 -type d -name '[0-9][0-9]_*' | sort); do
  echo "Processing directory: $dir"

  if [[ -f "$dir/startup.sh" ]]; then
    script="startup.sh"
  elif [[ -f "$dir/run_all.sh" ]]; then
    script="run_all.sh"
  else
    echo "[!] No startup.sh or run_all.sh found in $dir, skipping."
    continue
  fi

  echo "=======================================" | tee -a "$logfile"
  echo "Running $script in $dir" | tee -a "$logfile"
  (
    cd "$dir"
    bash "$script"
  ) 2>&1 | tee -a "$logfile"
  echo "Finished $script in $dir" | tee -a "$logfile"
  echo "=======================================" | tee -a "$logfile"

  next_dir=$(find . -maxdepth 1 -type d -name '[0-9][0-9]_*' | sort | awk -v d="${dir%/}" 'found { print; exit } $0 == d { found=1 }')

  if [[ -n "$next_dir" ]]; then
	 read -r -p "Do you want to proceed to the next stage: $next_dir? (Y/n): " ans
	 ans=${ans:-Y}  
		if [[ "$ans" != [Yy] ]]; then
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
