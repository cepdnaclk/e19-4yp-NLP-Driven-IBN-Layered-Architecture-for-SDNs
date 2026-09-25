from ryu.app import simple_switch_13
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import DEAD_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.ofproto import ether
from ryu.app.wsgi import WSGIApplication
from ryu.lib.packet import lldp
from ryu.topology import event as topo_event

from .intent_store import IntentStore
from .acl_manager import ACLManager
from .qos_manager import QoSManager
from .monitor_manager import MonitorManager
from .topology_manager import TopologyManager
from .dataplane_client import DataplaneClient
from .state_manager import StateManager
from .rest_controller import IBNRestController
from . import protocol_map
from . import ibn_instance_name


class IBNController(simple_switch_13.SimpleSwitch13):

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    _CONTEXTS = {'wsgi': WSGIApplication}

    def __init__(self, *args, **kwargs):
        super(IBNController, self).__init__(*args, **kwargs)
        self.datapaths = {}
        self.intent_store = IntentStore()
        self.acl_manager = ACLManager(self.intent_store, self.logger)
        self.qos_manager = QoSManager(self.intent_store, self.logger)
        self.monitor_manager = MonitorManager(self.logger)
        self.dataplane_client = DataplaneClient(self.datapaths, self.logger)
        self.topology_manager = TopologyManager(
            self, self.monitor_manager, self.logger, self.dataplane_client)
        self.state_manager = StateManager(
            self, self.monitor_manager, self.topology_manager,
            self.dataplane_client, self.intent_store)

        wsgi = kwargs['wsgi']
        wsgi.register(IBNRestController, {ibn_instance_name: self})

        self.monitor_manager.start(self.datapaths)
        self.dataplane_client.start()
        self.logger.info('IBN Controller initialized')

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        # Start from an empty pipeline: flows left from a previous controller
        # run (or the old single-table layout) would bypass it.
        datapath.send_msg(parser.OFPFlowMod(
            datapath=datapath, command=ofproto.OFPFC_DELETE,
            table_id=ofproto.OFPTT_ALL, out_port=ofproto.OFPP_ANY,
            out_group=ofproto.OFPG_ANY, match=parser.OFPMatch()))

        # Table-miss to the controller, in the L2 table (see add_flow)
        super(IBNController, self).switch_features_handler(ev)

        self.datapaths[datapath.id] = datapath

        # LLDP to the controller for link discovery. ryu.topology.switches
        # installs the same rule from its own thread, which can run before the
        # delete above; re-adding it here makes the order irrelevant.
        self._install(datapath, protocol_map.TABLE_CLASSIFY, 0xFFFF,
                      parser.OFPMatch(eth_type=ether.ETH_TYPE_LLDP,
                                      eth_dst=lldp.LLDP_MAC_NEAREST_BRIDGE),
                      [parser.OFPInstructionActions(
                          ofproto.OFPIT_APPLY_ACTIONS,
                          [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                                  ofproto.OFPCML_NO_BUFFER)])])

        # Install ARP pass-through at high priority
        self._install(datapath, protocol_map.TABLE_CLASSIFY, 65534,
                      parser.OFPMatch(eth_type=ether.ETH_TYPE_ARP),
                      [parser.OFPInstructionActions(
                          ofproto.OFPIT_APPLY_ACTIONS,
                          [parser.OFPActionOutput(ofproto.OFPP_NORMAL)])])

        # Baseline classification: DSCP -> egress queue, then the ACL table
        for dscp, queue_id in sorted(protocol_map.DSCP_QUEUE_MAP.items()):
            self._install(datapath, protocol_map.TABLE_CLASSIFY,
                          protocol_map.DSCP_CLASS_PRIORITY,
                          parser.OFPMatch(eth_type=ether.ETH_TYPE_IP, ip_dscp=dscp),
                          [parser.OFPInstructionActions(
                              ofproto.OFPIT_APPLY_ACTIONS,
                              [parser.OFPActionSetQueue(queue_id)]),
                           parser.OFPInstructionGotoTable(protocol_map.TABLE_ACL)])

        # Everything else continues unclassified (queue 0)
        self._install(datapath, protocol_map.TABLE_CLASSIFY, 0, parser.OFPMatch(),
                      [parser.OFPInstructionGotoTable(protocol_map.TABLE_ACL)])
        self._install(datapath, protocol_map.TABLE_ACL, 0, parser.OFPMatch(),
                      [parser.OFPInstructionGotoTable(protocol_map.TABLE_L2)])

        # Meters are optional in OVS; QoSManager falls back to queues
        datapath.send_msg(parser.OFPMeterFeaturesStatsRequest(datapath, 0))
        self.logger.info('Switch connected: dpid=%016x', datapath.id)

    @staticmethod
    def _install(datapath, table_id, priority, match, instructions):
        datapath.send_msg(datapath.ofproto_parser.OFPFlowMod(
            datapath=datapath, table_id=table_id, priority=priority,
            match=match, instructions=instructions))

    def add_flow(self, datapath, priority, match, actions, buffer_id=None):
        """simple_switch_13's learned flows and table-miss, in the L2 table."""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        kwargs = {'buffer_id': buffer_id} if buffer_id else {}
        datapath.send_msg(parser.OFPFlowMod(
            datapath=datapath, table_id=protocol_map.TABLE_L2,
            priority=priority, match=match, instructions=inst, **kwargs))
        self.monitor_manager.count(datapath.id, 'flow_mod')

    @set_ev_cls(ofp_event.EventOFPMeterFeaturesStatsReply, MAIN_DISPATCHER)
    def _meter_features_handler(self, ev):
        dpid = ev.msg.datapath.id
        max_meter = max([f.max_meter for f in ev.msg.body] or [0])
        self.qos_manager.meter_supported[dpid] = max_meter > 0
        self.logger.info('dpid=%016x meter support: %s (max_meter=%d)',
                         dpid, max_meter > 0, max_meter)

    @set_ev_cls(ofp_event.EventOFPStateChange,
                [MAIN_DISPATCHER, DEAD_DISPATCHER])
    def _state_change_handler(self, ev):
        datapath = ev.datapath
        if ev.state == MAIN_DISPATCHER:
            if datapath.id not in self.datapaths:
                self.logger.info('Datapath registered: %016x', datapath.id)
                self.datapaths[datapath.id] = datapath
        elif ev.state == DEAD_DISPATCHER:
            if datapath.id in self.datapaths:
                self.logger.info('Datapath unregistered: %016x', datapath.id)
                del self.datapaths[datapath.id]

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def _flow_stats_reply_handler(self, ev):
        self.monitor_manager.handle_flow_stats(ev)

    @set_ev_cls(ofp_event.EventOFPPortStatsReply, MAIN_DISPATCHER)
    def _port_stats_reply_handler(self, ev):
        self.monitor_manager.handle_port_stats(ev)

    @set_ev_cls(ofp_event.EventOFPQueueStatsReply, MAIN_DISPATCHER)
    def _queue_stats_reply_handler(self, ev):
        self.monitor_manager.handle_queue_stats(ev)

    @set_ev_cls(ofp_event.EventOFPTableStatsReply, MAIN_DISPATCHER)
    def _table_stats_reply_handler(self, ev):
        self.monitor_manager.handle_table_stats(ev)

    @set_ev_cls(ofp_event.EventOFPPortDescStatsReply, MAIN_DISPATCHER)
    def _port_desc_reply_handler(self, ev):
        self.monitor_manager.handle_port_desc(ev)

    @set_ev_cls(ofp_event.EventOFPEchoReply, MAIN_DISPATCHER)
    def _echo_reply_handler(self, ev):
        self.monitor_manager.handle_echo_reply(ev)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _count_packet_in(self, ev):
        self.monitor_manager.count(ev.msg.datapath.id, 'packet_in')

    @set_ev_cls(ofp_event.EventOFPPortStatus, MAIN_DISPATCHER)
    def _port_status_handler(self, ev):
        self.monitor_manager.count(ev.msg.datapath.id, 'port_status')

    @set_ev_cls([topo_event.EventSwitchEnter, topo_event.EventSwitchLeave,
                 topo_event.EventLinkAdd, topo_event.EventLinkDelete])
    def _topology_change_handler(self, ev):
        self.monitor_manager.topology_changed()

    def apply_intent(self, intent_config):
        config = intent_config.get('config', intent_config)
        intent_id = config.get('intent_id')
        user_role = config.get('user_role', 'user')

        if not intent_id:
            return {'error': 'Missing intent_id'}

        # Store the intent
        stored = self.intent_store.add_intent(intent_id, config)

        # Apply ACL rules
        acl_config = config.get('ACL', {})
        if acl_config:
            self.acl_manager.apply_acl_rules(
                self.datapaths, acl_config, intent_id, user_role)

        # Apply QoS rules
        qos_config = config.get('QOS', config.get('QoS', {}))
        qos_result = None
        if qos_config and qos_config.get('protocol'):
            qos_result = self.qos_manager.apply_qos(
                self.datapaths, qos_config, intent_id, user_role)

        self.logger.info('Intent applied: %s', intent_id)
        result = {
            'intent_id': intent_id,
            'status': 'applied',
            'cookie': stored['cookie'],
            'switches': len(self.datapaths),
        }
        if qos_result:
            result['qos'] = qos_result
        return result

    def delete_intent(self, intent_id):
        intent = self.intent_store.get_intent(intent_id)
        if intent is None:
            return {'error': 'Intent not found: %s' % intent_id}

        config = intent['config']

        # Remove ACL rules
        acl_config = config.get('ACL', {})
        if acl_config:
            self.acl_manager.remove_acl_rules(self.datapaths, intent_id)

        # Remove QoS rules and meters
        qos_config = config.get('QOS', config.get('QoS', {}))
        if qos_config and qos_config.get('protocol'):
            self.qos_manager.remove_qos(self.datapaths, intent_id)

        self.intent_store.remove_intent(intent_id)
        self.logger.info('Intent deleted: %s', intent_id)
        return {'intent_id': intent_id, 'status': 'deleted'}
