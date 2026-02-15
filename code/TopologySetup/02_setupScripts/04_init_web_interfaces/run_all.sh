#!/bin/bash

echo "Opening all Web UIs in your browser..."
echo

open_url() {
    local desc="$1"
    local url="$2"

    echo "🌐 $desc → $url"
    nohup xdg-open "$url" >/dev/null 2>&1 &
}

# Data logs UI (Prometheus)
open_url "Prometheus Targets Page" "http://localhost:9090/targets"

# Monitoring dashboard (Grafana)
open_url "Grafana Dashboard" "http://localhost:3000"

echo
echo "All UIs are being opened in your default browser."

