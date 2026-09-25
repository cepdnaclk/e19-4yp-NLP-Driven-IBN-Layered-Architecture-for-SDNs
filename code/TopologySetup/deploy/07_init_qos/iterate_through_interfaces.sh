#!/bin/bash

# Get only interfaces with names like s1-eth1, h1-eth0, etc.
interfaces=$(ovs-vsctl list Interface | grep '^name' | awk -F'"' '{print $2}' | grep -E '^[a-zA-Z0-9]+-eth[0-9]+$')

for iface in $interfaces; do
  echo "Configuring QoS on interface: $iface"
  bash /tmp/init_queues.sh "$iface"
done

# QoS and Queue rows are root rows in ovsdb: nothing collects them once no port
# refers to them. Remove any left over from earlier runs.
used_qos=$(ovs-vsctl --bare --columns=qos list port | grep -oE '[0-9a-f-]{36}')
for qos in $(ovs-vsctl --bare --columns=_uuid list qos); do
  grep -q "$qos" <<< "$used_qos" || ovs-vsctl destroy qos "$qos"
done
used_queues=$(ovs-vsctl --bare --columns=queues list qos | grep -oE '[0-9a-f-]{36}')
for queue in $(ovs-vsctl --bare --columns=_uuid list queue); do
  grep -q "$queue" <<< "$used_queues" || ovs-vsctl destroy queue "$queue"
done
echo "QoS rows: $(ovs-vsctl --bare --columns=_uuid list qos | grep -c .), queue rows: $(ovs-vsctl --bare --columns=_uuid list queue | grep -c .)"
