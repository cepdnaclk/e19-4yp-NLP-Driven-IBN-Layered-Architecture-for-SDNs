from ryu.ofproto import ether
from ryu.lib.packet import in_proto

from . import protocol_map


class QoSManager(object):

    def __init__(self, intent_store, logger):
        self.intent_store = intent_store
        self.logger = logger
        self.meter_supported = {}  # dpid -> bool, from meter features replies
        self._warned_no_meter = set()

    def _parse_bandwidth(self, bw_str):
        """Parse bandwidth string like '100Mbps', '1G', '9.5G' to kbps."""
        if bw_str is None:
            return None
        bw_str = str(bw_str).strip().upper()
        if bw_str.endswith('GBPS') or bw_str.endswith('G'):
            num = bw_str.replace('GBPS', '').replace('G', '')
            return int(float(num) * 1000000)
        if bw_str.endswith('MBPS') or bw_str.endswith('M'):
            num = bw_str.replace('MBPS', '').replace('M', '')
            return int(float(num) * 1000)
        if bw_str.endswith('KBPS') or bw_str.endswith('K'):
            num = bw_str.replace('KBPS', '').replace('K', '')
            return int(float(num))
        # Assume Mbps if no unit
        return int(float(bw_str) * 1000)

    def apply_qos(self, datapaths, qos_config, intent_id, user_role):
        """Install the intent's QoS flows; returns how its rate is limited."""
        cookie = self.intent_store.get_cookie(intent_id)
        if cookie is None:
            self.logger.error('No cookie found for intent %s', intent_id)
            return None

        proto_key = qos_config.get('protocol', '').lower()
        priority_level = qos_config.get('priority', 'medium').lower()

        # Look up QoS profile
        profile = protocol_map.QOS_PROFILES.get(proto_key)
        if profile is None:
            self.logger.warning('No QoS profile for protocol: %s', proto_key)
            return None

        dscp_value = profile['dscp']

        # Determine bandwidth: use intent-specified or fall back to profile default
        bandwidth_kbps = self._parse_bandwidth(protocol_map.field(
            qos_config, 'bandwidth', 'max_rate'))
        if bandwidth_kbps is None:
            bandwidth_kbps = profile['bandwidth']

        flow_priority = protocol_map.QOS_PRIORITY_MAP.get(priority_level, 12000)
        queue_id = protocol_map.QOS_PRIORITY_QUEUE.get(
            priority_level, protocol_map.QUEUE_MEDIUM)

        # Resolve IP protocol from profile
        ip_proto_entry = protocol_map.PROTOCOL_MAP.get(proto_key)
        if ip_proto_entry is None:
            self.logger.warning('No protocol mapping for: %s', proto_key)
            return None
        ip_proto, default_port = ip_proto_entry

        # Without these the flow matched every packet of the protocol
        match_fields = {'eth_type': ether.ETH_TYPE_IP, 'ip_proto': ip_proto}
        src_ip = protocol_map.field(qos_config, 'src_ip', 'source_ip')
        dst_ip = protocol_map.field(qos_config, 'dst_ip', 'destination_ip')
        dst_port = protocol_map.field(qos_config, 'dst_port', 'destination_port')
        if src_ip:
            match_fields['ipv4_src'] = src_ip
        if dst_ip:
            match_fields['ipv4_dst'] = dst_ip
        if dst_port is not None:
            if ip_proto == in_proto.IPPROTO_TCP:
                match_fields['tcp_dst'] = int(dst_port)
            elif ip_proto == in_proto.IPPROTO_UDP:
                match_fields['udp_dst'] = int(dst_port)

        rate_limits = set()
        for dpid, datapath in datapaths.items():
            ofproto = datapath.ofproto
            parser = datapath.ofproto_parser

            inst = []

            # Meters give an exact per-intent limit, but OVS on the kernel
            # datapath before 2.10 has none and rejects any flow that
            # references one. There the intent is bounded by its queue's
            # max-rate instead (07_init_qos/init_queues.sh).
            if self.meter_supported.get(dpid):
                meter_id = self.intent_store.allocate_meter_id()
                self.intent_store.add_meter_id(intent_id, meter_id)
                bands = [parser.OFPMeterBandDrop(
                    rate=bandwidth_kbps, burst_size=0)]
                datapath.send_msg(parser.OFPMeterMod(
                    datapath=datapath,
                    command=ofproto.OFPMC_ADD,
                    flags=ofproto.OFPMF_KBPS,
                    meter_id=meter_id,
                    bands=bands,
                ))
                inst.append(parser.OFPInstructionMeter(meter_id=meter_id))
                rate_limits.add('meter')
                self.logger.debug(
                    'Meter %d installed on dpid=%016x rate=%d kbps',
                    meter_id, dpid, bandwidth_kbps)
            else:
                rate_limits.add('queue')
                if dpid not in self._warned_no_meter:
                    self._warned_no_meter.add(dpid)
                    self.logger.warning(
                        'dpid=%016x has no meter support; QoS rates are '
                        'bounded by egress queue max-rate instead', dpid)

            # Mark, queue, then continue through the ACL table
            actions = [
                parser.OFPActionSetField(ip_dscp=dscp_value),
                parser.OFPActionSetQueue(queue_id),
            ]
            inst.append(parser.OFPInstructionActions(
                ofproto.OFPIT_APPLY_ACTIONS, actions))
            inst.append(parser.OFPInstructionGotoTable(protocol_map.TABLE_ACL))

            mod = parser.OFPFlowMod(
                datapath=datapath,
                table_id=protocol_map.TABLE_CLASSIFY,
                priority=flow_priority,
                match=parser.OFPMatch(**match_fields),
                instructions=inst,
                cookie=cookie,
                cookie_mask=0xFFFFFFFFFFFFFFFF,
            )
            datapath.send_msg(mod)
            self.logger.debug(
                'QoS flow installed on dpid=%016x dscp=%d queue=%d',
                dpid, dscp_value, queue_id)

        self.logger.info('QoS applied for intent %s (protocol=%s, priority=%s, queue=%d)',
                         intent_id, proto_key, priority_level, queue_id)
        return {
            'queue': queue_id,
            'rate_limit': 'meter' if rate_limits == {'meter'} else 'queue',
        }

    def remove_qos(self, datapaths, intent_id):
        cookie = self.intent_store.get_cookie(intent_id)
        intent = self.intent_store.get_intent(intent_id)
        if cookie is None or intent is None:
            return

        meter_ids = intent.get('meter_ids', [])

        for dpid, datapath in datapaths.items():
            ofproto = datapath.ofproto
            parser = datapath.ofproto_parser

            # Delete flows by cookie
            match = parser.OFPMatch()
            mod = parser.OFPFlowMod(
                datapath=datapath,
                command=ofproto.OFPFC_DELETE,
                table_id=ofproto.OFPTT_ALL,
                out_port=ofproto.OFPP_ANY,
                out_group=ofproto.OFPG_ANY,
                match=match,
                cookie=cookie,
                cookie_mask=0xFFFFFFFFFFFFFFFF,
            )
            datapath.send_msg(mod)

            # Delete meters
            for meter_id in meter_ids:
                meter_mod = parser.OFPMeterMod(
                    datapath=datapath,
                    command=ofproto.OFPMC_DELETE,
                    meter_id=meter_id,
                )
                datapath.send_msg(meter_mod)

            self.logger.debug(
                'QoS removed on dpid=%016x for intent %s', dpid, intent_id)
