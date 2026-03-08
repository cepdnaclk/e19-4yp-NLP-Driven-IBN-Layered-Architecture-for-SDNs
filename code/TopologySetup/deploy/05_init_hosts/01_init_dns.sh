#!/bin/bash

end=$(grep '^totalHosts:' .serverProfile.yaml | cut -d':' -f2 | tr -d ' ')

for i in $(seq 1 "$end"); do
    container="mn.d$i"
    echo "[*] Updating /etc/resolv.conf in container: $container"
    docker exec "$container" bash -c 'echo "nameserver 8.8.8.8" | tee /etc/resolv.conf > /dev/null'
done

echo "[✔] DNS updated in all containers from mn.d1 to mn.d$end."
