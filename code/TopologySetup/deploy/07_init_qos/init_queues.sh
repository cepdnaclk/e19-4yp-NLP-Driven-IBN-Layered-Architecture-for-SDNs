#!/bin/bash

# Configures the four OVS egress queues on one switch port (runs inside containernet).
#
#   queue  class         min-rate   max-rate      (share of the link capacity)
#   0      best effort   10%        100%
#   1      high          50%        100%
#   2      medium        12.5%      50%
#   3      low           2.5%       12.5%
#
# The controller steers traffic into these queues with OpenFlow set_queue, which
# marks packets with priority 1:(queue+1). Only an HTB whose handle is 1: can
# classify that, i.e. the one OVS builds for QoS type linux-htb. Mininet's TCLink
# shapes the inter-switch links with its own root qdisc (htb 5: + netem), which
# made the OVS queues inert on exactly the bottleneck links. So:
#   1. read the link's shaping (rate + netem delay/loss) from TCLink once and keep
#      it in the port's other_config, so re-runs do not depend on TCLink,
#   2. size the queues from that real rate (not the veth's nominal 10 Gbit/s),
#   3. replace TCLink's qdisc with the OVS HTB (handle 1:),
#   4. re-attach the netem delay/loss under every queue class.

iface="$1"

to_bps() {
    local value unit
    value=$(echo "$1" | sed -E 's/^([0-9.]+).*/\1/')
    unit=$(echo "$1" | sed -E 's/^[0-9.]+//')
    case "$unit" in
        Gbit) awk -v v="$value" 'BEGIN { printf "%d", v * 1000000000 }' ;;
        Mbit) awk -v v="$value" 'BEGIN { printf "%d", v * 1000000 }' ;;
        Kbit) awk -v v="$value" 'BEGIN { printf "%d", v * 1000 }' ;;
        bit)  awk -v v="$value" 'BEGIN { printf "%d", v }' ;;
        *)    echo "" ;;
    esac
}

stored() {
    ovs-vsctl --if-exists get port "$iface" "other_config:$1" 2>/dev/null | tr -d '"'
}

# --- 1. Link shaping: stored from an earlier run, else taken from TCLink ---
link_rate=$(stored link-rate-bps)
link_netem=$(stored link-netem)

root_handle=$(tc qdisc show dev "$iface" | awk '$0 ~ / root / { print $3; exit }')

if [[ -z "$link_rate" && "$root_handle" != "1:" ]]; then
    tclink_rate=$(tc class show dev "$iface" | sed -nE 's/^class htb [0-9]+:[0-9]+ root .* rate ([0-9.]+[A-Za-z]+).*/\1/p' | head -n 1)
    if [[ -n "$tclink_rate" ]]; then
        link_rate=$(to_bps "$tclink_rate")
    fi
    link_netem=$(tc qdisc show dev "$iface" | sed -nE 's/^qdisc netem [0-9]+: (root|parent [0-9a-f]+:[0-9a-f]+) (.*)$/\2/p' | head -n 1)
    ovs-vsctl set port "$iface" other_config:link-rate-bps="${link_rate:-0}" other_config:link-netem="\"$link_netem\""
fi

# --- 2. Capacity: the shaped rate, else the interface's nominal speed ---
if [[ -n "$link_rate" && "$link_rate" != "0" ]]; then
    bps=$link_rate
else
    speed=$(ethtool "$iface" 2>/dev/null | grep Speed | awk '{print $2}' | sed 's/Mb\/s//')
    bps=$((speed * 1000000))
fi

min_q0=$((bps / 10)); max_q0=$bps
min_q1=$((bps / 2));  max_q1=$bps
min_q2=$((bps / 8));  max_q2=$((bps / 2))
min_q3=$((bps / 40)); max_q3=$((bps / 8))

# --- 3. Let OVS own the root qdisc ---
# Clearing first makes OVS forget its cached tc state, so it rebuilds its HTB
# instead of editing one that no longer exists. QoS rows are root rows in
# ovsdb, so the old one (and with it its queues) must be destroyed explicitly
# or every re-run leaves it behind.
old_qos=$(ovs-vsctl get port "$iface" qos)
ovs-vsctl clear port "$iface" qos
if [[ "$old_qos" != "[]" ]]; then
    old_queues=$(ovs-vsctl --if-exists get qos "$old_qos" queues | grep -oE '[0-9a-f-]{36}')
    ovs-vsctl --if-exists destroy qos "$old_qos"
    for queue in $old_queues; do
        ovs-vsctl --if-exists destroy queue "$queue"
    done
fi
if [[ -n "$(tc qdisc show dev "$iface" | awk '$0 ~ / root / && $3 != "1:"')" ]]; then
    tc qdisc del dev "$iface" root 2>/dev/null
fi

ovs-vsctl set port "$iface" qos=@newqos \
  -- --id=@newqos create qos type=linux-htb other-config:max-rate=$bps \
  queues:0=@q0 queues:1=@q1 queues:2=@q2 queues:3=@q3 \
  -- --id=@q0 create queue other-config:min-rate=$min_q0 other-config:max-rate=$max_q0 \
  -- --id=@q1 create queue other-config:min-rate=$min_q1 other-config:max-rate=$max_q1 \
  -- --id=@q2 create queue other-config:min-rate=$min_q2 other-config:max-rate=$max_q2 \
  -- --id=@q3 create queue other-config:min-rate=$min_q3 other-config:max-rate=$max_q3 >/dev/null

# --- 4. Re-attach the link delay/loss under every queue class ---
if [[ -n "$link_netem" ]]; then
    for _ in $(seq 1 50); do
        tc class show dev "$iface" | grep -q '^class htb 1:4 ' && break
        sleep 0.1
    done
    for class in 1 2 3 4; do
        tc qdisc replace dev "$iface" parent 1:$class handle $((class + 10)): netem $link_netem
    done
fi

echo "  $iface: capacity ${bps} bit/s, netem: ${link_netem:-none}"
