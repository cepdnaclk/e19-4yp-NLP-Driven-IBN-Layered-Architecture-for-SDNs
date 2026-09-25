import collections
import struct
import time

from ryu.lib import hub


def _window(values):
    """mean / max / p95 of a list of numbers (empty -> zeros)."""
    if not values:
        return {'mean': 0.0, 'max': 0.0, 'p95': 0.0}
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
    return {'mean': sum(values) / len(values), 'max': ordered[-1], 'p95': p95}


class MonitorManager(object):

    POLL_INTERVAL = 5   # seconds
    HISTORY = 12        # samples kept per series (one minute)
    ECHO_MAGIC = b'IBNR'

    def __init__(self, logger):
        self.logger = logger
        self._flow_stats = {}   # dpid -> list of flow stat dicts
        self._port_stats = {}   # dpid -> list of port stat dicts
        self._prev_port_sample = {}  # (dpid, port_no) -> (time, tx_bytes, rx_bytes)
        self._prev_flow_sample = {}  # (dpid, flow key) -> (time, bytes, packets)
        self._prev_queue_sample = {}  # (dpid, port, queue) -> (time, tx_bytes)
        self._port_history = collections.defaultdict(
            lambda: collections.deque(maxlen=self.HISTORY))
        self._queue_stats = {}  # dpid -> list of queue stat dicts
        self._table_stats = {}  # dpid -> list of table stat dicts
        self._port_desc = {}    # dpid -> {port_no: {'name', 'up'}}
        self._echo_rtt = {}     # dpid -> seconds
        self._stats_at = {}     # dpid -> time of the last port stats reply
        self.counters = collections.defaultdict(lambda: collections.Counter())
        self.counter_rates = {}  # dpid -> {name: per-second rate}
        self._prev_counters = None
        self.topology_changes = 0
        self.last_topology_change = None
        self._monitor_thread = None

    def start(self, datapaths_ref):
        """Start the polling thread. datapaths_ref is a dict reference that
        will be read each cycle (shared with IBNController)."""
        self._datapaths_ref = datapaths_ref
        self._monitor_thread = hub.spawn(self._monitor_loop)

    def _monitor_loop(self):
        while True:
            for dp in list(self._datapaths_ref.values()):
                self._request_stats(dp)
            self._update_counter_rates()
            hub.sleep(self.POLL_INTERVAL)

    def _update_counter_rates(self):
        now = time.time()
        prev, self._prev_counters = self._prev_counters, (
            now, {dpid: dict(c) for dpid, c in self.counters.items()})
        if prev is None or now <= prev[0]:
            return
        elapsed = now - prev[0]
        self.counter_rates = {
            dpid: {name: (value - prev[1].get(dpid, {}).get(name, 0)) / elapsed
                   for name, value in counts.items()}
            for dpid, counts in self._prev_counters[1].items()}

    def _request_stats(self, datapath):
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        req = parser.OFPFlowStatsRequest(datapath)
        datapath.send_msg(req)

        req = parser.OFPPortStatsRequest(datapath, 0, ofproto.OFPP_ANY)
        datapath.send_msg(req)

        datapath.send_msg(parser.OFPQueueStatsRequest(
            datapath, 0, ofproto.OFPP_ANY, ofproto.OFPQ_ALL))
        datapath.send_msg(parser.OFPTableStatsRequest(datapath, 0))
        datapath.send_msg(parser.OFPPortDescStatsRequest(datapath, 0))
        datapath.send_msg(parser.OFPEchoRequest(
            datapath, data=self.ECHO_MAGIC + struct.pack('!d', time.time())))

    # --- Event counters (fed by IBNController handlers) ---

    def count(self, dpid, name, amount=1):
        self.counters[dpid][name] += amount

    def topology_changed(self):
        self.topology_changes += 1
        self.last_topology_change = time.time()

    # --- Reply handlers ---

    @staticmethod
    def _flow_key(stat):
        return (stat.table_id, stat.priority, stat.cookie,
                tuple(sorted((k, str(v)) for k, v in stat.match.items())))

    def handle_flow_stats(self, ev):
        body = ev.msg.body
        dpid = ev.msg.datapath.id
        now = time.time()

        stats = []
        seen = set()
        for stat in body:
            key = (dpid, self._flow_key(stat))
            seen.add(key)
            prev = self._prev_flow_sample.get(key)
            self._prev_flow_sample[key] = (now, stat.byte_count, stat.packet_count)
            byte_rate, packet_rate = 0.0, 0.0
            if prev is not None and now > prev[0] and stat.byte_count >= prev[1]:
                byte_rate = (stat.byte_count - prev[1]) * 8 / (now - prev[0])
                packet_rate = (stat.packet_count - prev[2]) / (now - prev[0])
            entry = {
                'priority': stat.priority,
                'cookie': stat.cookie,
                'packet_count': stat.packet_count,
                'byte_count': stat.byte_count,
                'duration_sec': stat.duration_sec,
                'table_id': stat.table_id,
                'match': {k: v for k, v in stat.match.items()},
                'bps': byte_rate,
                'pps': packet_rate,
            }
            # Extract action info
            if stat.instructions:
                actions = []
                for inst in stat.instructions:
                    if hasattr(inst, 'actions'):
                        for a in inst.actions:
                            actions.append(str(a))
                entry['actions'] = actions
            stats.append(entry)

        # Forget flows that no longer exist on this switch
        for key in [k for k in self._prev_flow_sample if k[0] == dpid and k not in seen]:
            del self._prev_flow_sample[key]
        self._flow_stats[dpid] = stats

    def _port_rates(self, dpid, stat, now):
        """Return (tx_bps, rx_bps) since the previous sample of this port."""
        key = (dpid, stat.port_no)
        prev = self._prev_port_sample.get(key)
        self._prev_port_sample[key] = (now, stat.tx_bytes, stat.rx_bytes)
        if prev is None:
            return 0.0, 0.0
        elapsed = now - prev[0]
        # Counters go backwards when a port or switch is recreated
        if elapsed <= 0 or stat.tx_bytes < prev[1] or stat.rx_bytes < prev[2]:
            return 0.0, 0.0
        return ((stat.tx_bytes - prev[1]) * 8 / elapsed,
                (stat.rx_bytes - prev[2]) * 8 / elapsed)

    def handle_port_stats(self, ev):
        body = ev.msg.body
        dpid = ev.msg.datapath.id
        now = time.time()

        stats = []
        for stat in body:
            tx_bps, rx_bps = self._port_rates(dpid, stat, now)
            self._port_history[(dpid, stat.port_no)].append(
                (now, tx_bps, rx_bps, stat.tx_packets, stat.rx_packets,
                 stat.tx_dropped + stat.rx_dropped))
            stats.append({
                'port_no': stat.port_no,
                'rx_packets': stat.rx_packets,
                'rx_bytes': stat.rx_bytes,
                'rx_errors': stat.rx_errors,
                'tx_packets': stat.tx_packets,
                'tx_bytes': stat.tx_bytes,
                'tx_errors': stat.tx_errors,
                'rx_dropped': stat.rx_dropped,
                'tx_dropped': stat.tx_dropped,
                'tx_bps': tx_bps,
                'rx_bps': rx_bps,
            })

        self._port_stats[dpid] = stats
        self._stats_at[dpid] = now

    def handle_queue_stats(self, ev):
        dpid = ev.msg.datapath.id
        now = time.time()
        stats = []
        for stat in ev.msg.body:
            key = (dpid, stat.port_no, stat.queue_id)
            prev = self._prev_queue_sample.get(key)
            self._prev_queue_sample[key] = (now, stat.tx_bytes)
            bps = 0.0
            if prev is not None and now > prev[0] and stat.tx_bytes >= prev[1]:
                bps = (stat.tx_bytes - prev[1]) * 8 / (now - prev[0])
            stats.append({
                'port_no': stat.port_no,
                'queue_id': stat.queue_id,
                'tx_bytes': stat.tx_bytes,
                'tx_packets': stat.tx_packets,
                'tx_errors': stat.tx_errors,
                'tx_bps': bps,
            })
        self._queue_stats[dpid] = stats

    def handle_table_stats(self, ev):
        dpid = ev.msg.datapath.id
        # OVS reports all 254 tables; keep the ones in use or looked up
        self._table_stats[dpid] = [
            {'table_id': s.table_id, 'active_count': s.active_count,
             'lookup_count': s.lookup_count, 'matched_count': s.matched_count}
            for s in ev.msg.body if s.active_count or s.lookup_count]

    def handle_port_desc(self, ev):
        dpid = ev.msg.datapath.id
        ofproto = ev.msg.datapath.ofproto
        desc = {}
        for p in ev.msg.body:
            if p.port_no > ofproto.OFPP_MAX:
                continue
            name = p.name.decode() if isinstance(p.name, bytes) else p.name
            down = bool(p.state & ofproto.OFPPS_LINK_DOWN or
                        p.config & ofproto.OFPPC_PORT_DOWN)
            desc[p.port_no] = {'name': name, 'up': not down}
        self._port_desc[dpid] = desc

    def handle_echo_reply(self, ev):
        data = ev.msg.data or b''
        if len(data) != len(self.ECHO_MAGIC) + 8 or not data.startswith(self.ECHO_MAGIC):
            return  # an echo this manager did not send
        sent = struct.unpack('!d', data[len(self.ECHO_MAGIC):])[0]
        self._echo_rtt[ev.msg.datapath.id] = time.time() - sent

    # --- Accessors ---

    def get_flow_stats(self, dpid, filters=None):
        stats = self._flow_stats.get(dpid, [])
        if not filters:
            return stats

        # Optional filtering by LOGS config fields
        filtered = []
        filter_port = None
        filter_host = None
        if isinstance(filters, list):
            for f in filters:
                if f.get('ports'):
                    filter_port = int(f['ports'])
                if f.get('hosts'):
                    filter_host = f['hosts']

        for entry in stats:
            match = entry.get('match', {})
            if filter_port is not None:
                if (match.get('tcp_dst') != filter_port and
                        match.get('udp_dst') != filter_port and
                        match.get('tcp_src') != filter_port and
                        match.get('udp_src') != filter_port):
                    continue
            if filter_host is not None:
                if (match.get('ipv4_src') != filter_host and
                        match.get('ipv4_dst') != filter_host):
                    continue
            filtered.append(entry)

        return filtered

    def get_port_stats(self, dpid):
        return self._port_stats.get(dpid, [])

    def get_queue_stats(self, dpid):
        return self._queue_stats.get(dpid, [])

    def get_table_stats(self, dpid):
        return self._table_stats.get(dpid, [])

    def get_port_desc(self, dpid):
        return self._port_desc.get(dpid, {})

    def get_echo_rtt(self, dpid):
        return self._echo_rtt.get(dpid)

    def get_stats_age(self, dpid):
        at = self._stats_at.get(dpid)
        return None if at is None else time.time() - at

    def get_port_window(self, dpid, port_no):
        """Window stats of tx/rx rate plus packet/drop deltas over the window."""
        hist = list(self._port_history.get((dpid, port_no), ()))
        window = {'tx_bps': _window([h[1] for h in hist]),
                  'rx_bps': _window([h[2] for h in hist]),
                  'samples': len(hist)}
        if len(hist) >= 2:
            window['tx_packets'] = hist[-1][3] - hist[0][3]
            window['rx_packets'] = hist[-1][4] - hist[0][4]
            window['dropped'] = hist[-1][5] - hist[0][5]
            window['seconds'] = hist[-1][0] - hist[0][0]
        return window
