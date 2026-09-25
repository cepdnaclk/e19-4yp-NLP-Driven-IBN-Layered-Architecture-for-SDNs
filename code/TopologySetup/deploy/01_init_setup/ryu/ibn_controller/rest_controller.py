import json
import time

from ryu.app.wsgi import ControllerBase
from ryu.app.wsgi import Response
from ryu.app.wsgi import route

from . import ibn_instance_name
from . import protocol_map
from .protocol_map import in_priority_range

ibn_url_base = '/ibn'


class IBNRestController(ControllerBase):

    def __init__(self, req, link, data, **config):
        super(IBNRestController, self).__init__(req, link, data, **config)
        self.ibn_app = data[ibn_instance_name]

    # --- Intent CRUD ---

    @route('ibn', ibn_url_base + '/intents', methods=['POST'])
    def post_intent(self, req, **kwargs):
        try:
            body = req.json if req.body else {}
        except ValueError:
            return self._error_response(400, 'Invalid JSON')

        result = self.ibn_app.apply_intent(body)
        if 'error' in result:
            return self._error_response(400, result['error'])

        return self._json_response(result, status=201)

    @route('ibn', ibn_url_base + '/intents', methods=['GET'])
    def list_intents(self, req, **kwargs):
        intents = self.ibn_app.intent_store.get_all_intents()
        result = {}
        for intent_id, data in intents.items():
            result[intent_id] = {
                'intent_id': data['intent_id'],
                'status': data['status'],
                'cookie': data['cookie'],
                'created_at': data['created_at'],
            }
        return self._json_response(result)

    @route('ibn', ibn_url_base + '/intents/{intent_id}', methods=['GET'])
    def get_intent(self, req, **kwargs):
        intent_id = kwargs.get('intent_id')
        intent = self.ibn_app.intent_store.get_intent(intent_id)
        if intent is None:
            return self._error_response(404, 'Intent not found')

        result = {
            'intent_id': intent['intent_id'],
            'config': intent['config'],
            'status': intent['status'],
            'cookie': intent['cookie'],
            'meter_ids': intent['meter_ids'],
            'created_at': intent['created_at'],
        }
        return self._json_response(result)

    @route('ibn', ibn_url_base + '/intents/{intent_id}', methods=['DELETE'])
    def delete_intent(self, req, **kwargs):
        intent_id = kwargs.get('intent_id')
        result = self.ibn_app.delete_intent(intent_id)
        if 'error' in result:
            return self._error_response(404, result['error'])
        return self._json_response(result)

    # --- Stats ---

    @route('ibn', ibn_url_base + '/stats/flows/{dpid}', methods=['GET'])
    def get_flow_stats(self, req, **kwargs):
        dpid = self._parse_dpid(kwargs.get('dpid'))
        if dpid is None:
            return self._error_response(400, 'Invalid dpid')

        if dpid not in self.ibn_app.datapaths:
            return self._error_response(404, 'Switch not found')

        stats = self.ibn_app.monitor_manager.get_flow_stats(dpid)
        return self._json_response({'dpid': dpid, 'flows': stats})

    @route('ibn', ibn_url_base + '/stats/ports/{dpid}', methods=['GET'])
    def get_port_stats(self, req, **kwargs):
        dpid = self._parse_dpid(kwargs.get('dpid'))
        if dpid is None:
            return self._error_response(400, 'Invalid dpid')

        if dpid not in self.ibn_app.datapaths:
            return self._error_response(404, 'Switch not found')

        stats = self.ibn_app.monitor_manager.get_port_stats(dpid)
        return self._json_response({'dpid': dpid, 'ports': stats})

    # --- ACL and QoS Rules ---

    @route('ibn', ibn_url_base + '/rules/acl', methods=['GET'])
    def list_acl_rules(self, req, **kwargs):
        acl_rules = []
        for dpid in self.ibn_app.datapaths:
            flows = self.ibn_app.monitor_manager.get_flow_stats(dpid)
            for flow in flows:
                pri = flow.get('priority', 0)
                if in_priority_range(pri, protocol_map.ACL_PRIORITY_RANGE):
                    flow['dpid'] = dpid
                    flow['dpid_hex'] = '%016x' % dpid
                    flow['rule_type'] = 'deny' if flow.get('actions') == [] or not flow.get('actions') else 'allow'
                    acl_rules.append(flow)
        return self._json_response({'acl_rules': acl_rules})

    @route('ibn', ibn_url_base + '/rules/qos', methods=['GET'])
    def list_qos_rules(self, req, **kwargs):
        qos_rules = []
        for dpid in self.ibn_app.datapaths:
            flows = self.ibn_app.monitor_manager.get_flow_stats(dpid)
            for flow in flows:
                pri = flow.get('priority', 0)
                if in_priority_range(pri, protocol_map.QOS_PRIORITY_RANGE):
                    flow['dpid'] = dpid
                    flow['dpid_hex'] = '%016x' % dpid
                    qos_rules.append(flow)
        return self._json_response({'qos_rules': qos_rules})

    # --- Switches ---

    @route('ibn', ibn_url_base + '/switches', methods=['GET'])
    def list_switches(self, req, **kwargs):
        switches = []
        for dpid, dp in self.ibn_app.datapaths.items():
            switches.append({
                'dpid': dpid,
                'dpid_hex': '%016x' % dpid,
            })
        return self._json_response({'switches': switches})

    # --- Topology ---

    @route('ibn', ibn_url_base + '/topology', methods=['GET'])
    def get_topology(self, req, **kwargs):
        try:
            graph = self.ibn_app.topology_manager.build_graph()
        except Exception as e:
            self.ibn_app.logger.exception('Failed to build topology graph')
            return self._error_response(500, 'Topology unavailable: %s' % e)
        return self._json_response(graph)

    # --- Network state ---

    @route('ibn', ibn_url_base + '/state', methods=['GET'])
    def get_state(self, req, **kwargs):
        try:
            state = self.ibn_app.state_manager.build_state()
        except Exception as e:
            self.ibn_app.logger.exception('Failed to build network state')
            return self._error_response(500, 'State unavailable: %s' % e)
        if req.params.get('vector') == 'only':
            state = {'timestamp': state['timestamp'], 'vector': state['vector']}
        return self._json_response(state)

    @route('ibn', '/metrics', methods=['GET'])
    def get_metrics(self, req, **kwargs):
        try:
            text = self.ibn_app.state_manager.prometheus_text()
        except Exception as e:
            self.ibn_app.logger.exception('Failed to render metrics')
            return self._error_response(500, 'Metrics unavailable: %s' % e)
        return Response(content_type='text/plain', charset='utf-8', text=text)

    # --- Health ---

    @route('ibn', ibn_url_base + '/health', methods=['GET'])
    def health_check(self, req, **kwargs):
        return self._json_response({
            'status': 'ok',
            'switches': len(self.ibn_app.datapaths),
            'intents': len(self.ibn_app.intent_store.get_all_intents()),
            'timestamp': time.time(),
        })

    # --- API Index ---

    @route('ibn', ibn_url_base + '/endpoints', methods=['GET'])
    def list_endpoints(self, req, **kwargs):
        endpoints = [
            {'method': 'GET',    'path': '/ibn/endpoints',             'description': 'List all available API endpoints'},
            {'method': 'GET',    'path': '/ibn/health',                'description': 'Health check'},
            {'method': 'GET',    'path': '/ibn/switches',              'description': 'List connected switches'},
            {'method': 'GET',    'path': '/ibn/topology',              'description': 'Switches, links and hosts as Node Graph nodes/edges'},
            {'method': 'GET',    'path': '/ibn/state',                 'description': 'Whole-network state (nodes, links, queues, demand, global) and flat vector; ?vector=only'},
            {'method': 'GET',    'path': '/metrics',                   'description': 'Prometheus metrics for the whole network state'},
            {
                'method': 'POST',
                'path': '/ibn/intents',
                'description': 'Apply a new intent configuration',
                'sample_body': {
                    'config': {
                        'intent_id': 'my-intent-1',
                        'user_role': 'user',
                        'ACL': {
                            'action': 'allow',
                            'src_ip': '192.168.1.0/24',
                            'dst_ip': '10.0.0.0/8',
                            'protocol': 'tcp',
                            'dst_port': 80
                        },
                        'QoS': {
                            'protocol': 'tcp',
                            'tos': 72,
                            'src_ip': '192.168.1.0/24',
                            'dst_ip': '10.0.0.0/8',
                            'min_rate': '1Mbps',
                            'max_rate': '10Mbps'
                        }
                    }
                }
            },
            {'method': 'GET',    'path': '/ibn/intents',              'description': 'List all active intents'},
            {'method': 'GET',    'path': '/ibn/intents/{intent_id}',  'description': 'Get a specific intent'},
            {'method': 'DELETE', 'path': '/ibn/intents/{intent_id}',  'description': 'Delete an intent and its rules'},
            {'method': 'GET',    'path': '/ibn/rules/acl',             'description': 'List all active ACL flow rules with hit counts'},
            {'method': 'GET',    'path': '/ibn/rules/qos',             'description': 'List all active QoS flow rules with hit counts'},
            {'method': 'GET',    'path': '/ibn/stats/flows/{dpid}',   'description': 'Flow statistics for a switch'},
            {'method': 'GET',    'path': '/ibn/stats/ports/{dpid}',   'description': 'Port statistics for a switch'},
        ]
        return self._json_response({'endpoints': endpoints})

    # --- Swagger UI ---

    @route('ibn', ibn_url_base + '/openapi', methods=['GET'])
    def openapi_spec(self, req, **kwargs):
        spec = {
            'openapi': '3.0.3',
            'info': {
                'title': 'IBN Controller API',
                'description': 'Intent-Based Networking REST API for the SDN controller',
                'version': '1.0.0',
            },
            'paths': {
                '/ibn/health': {
                    'get': {
                        'tags': ['System'],
                        'summary': 'Health check',
                        'responses': {
                            '200': {
                                'description': 'Controller health status',
                                'content': {'application/json': {'schema': {
                                    'type': 'object',
                                    'properties': {
                                        'status': {'type': 'string', 'example': 'ok'},
                                        'switches': {'type': 'integer'},
                                        'intents': {'type': 'integer'},
                                        'timestamp': {'type': 'number'},
                                    }
                                }}}
                            }
                        }
                    }
                },
                '/ibn/switches': {
                    'get': {
                        'tags': ['System'],
                        'summary': 'List connected switches',
                        'responses': {
                            '200': {
                                'description': 'List of switches',
                                'content': {'application/json': {'schema': {
                                    'type': 'object',
                                    'properties': {
                                        'switches': {
                                            'type': 'array',
                                            'items': {
                                                'type': 'object',
                                                'properties': {
                                                    'dpid': {'type': 'integer'},
                                                    'dpid_hex': {'type': 'string'},
                                                }
                                            }
                                        }
                                    }
                                }}}
                            }
                        }
                    }
                },
                '/ibn/topology': {
                    'get': {
                        'tags': ['System'],
                        'summary': 'Discovered topology as Grafana Node Graph nodes/edges',
                        'responses': {
                            '200': {
                                'description': 'Nodes (switches, hosts), edges (links) and a summary',
                                'content': {'application/json': {'schema': {
                                    'type': 'object',
                                    'properties': {
                                        'nodes': {'type': 'array', 'items': {'type': 'object'}},
                                        'edges': {'type': 'array', 'items': {'type': 'object'}},
                                        'summary': {'type': 'object'},
                                    }
                                }}}
                            }
                        }
                    }
                },
                '/ibn/state': {
                    'get': {
                        'tags': ['System'],
                        'summary': 'Whole-network state snapshot and flat state vector',
                        'parameters': [{'name': 'vector', 'in': 'query', 'required': False,
                                        'schema': {'type': 'string', 'enum': ['only']},
                                        'description': 'Return only the flat vector'}],
                        'responses': {
                            '200': {
                                'description': 'nodes, links, queues, demand, global and vector (names/values/mask)',
                                'content': {'application/json': {'schema': {'type': 'object'}}}
                            }
                        }
                    }
                },
                '/ibn/intents': {
                    'get': {
                        'tags': ['Intents'],
                        'summary': 'List all active intents',
                        'responses': {
                            '200': {
                                'description': 'Map of intent IDs to intent summaries',
                                'content': {'application/json': {'schema': {'type': 'object'}}}
                            }
                        }
                    },
                    'post': {
                        'tags': ['Intents'],
                        'summary': 'Apply a new intent configuration',
                        'requestBody': {
                            'required': True,
                            'content': {
                                'application/json': {
                                    'schema': {
                                        'type': 'object',
                                        'properties': {
                                            'config': {
                                                'type': 'object',
                                                'properties': {
                                                    'intent_id': {'type': 'string'},
                                                    'user_role': {'type': 'string'},
                                                    'ACL': {
                                                        'type': 'object',
                                                        'properties': {
                                                            'action': {'type': 'string', 'enum': ['allow', 'deny']},
                                                            'src_ip': {'type': 'string'},
                                                            'dst_ip': {'type': 'string'},
                                                            'protocol': {'type': 'string'},
                                                            'dst_port': {'type': 'integer'},
                                                        }
                                                    },
                                                    'QoS': {
                                                        'type': 'object',
                                                        'properties': {
                                                            'protocol': {'type': 'string'},
                                                            'tos': {'type': 'integer'},
                                                            'src_ip': {'type': 'string'},
                                                            'dst_ip': {'type': 'string'},
                                                            'min_rate': {'type': 'string'},
                                                            'max_rate': {'type': 'string'},
                                                        }
                                                    },
                                                }
                                            }
                                        }
                                    },
                                    'example': {
                                        'config': {
                                            'intent_id': 'my-intent-1',
                                            'user_role': 'user',
                                            'ACL': {
                                                'action': 'allow',
                                                'src_ip': '192.168.1.0/24',
                                                'dst_ip': '10.0.0.0/8',
                                                'protocol': 'tcp',
                                                'dst_port': 80,
                                            },
                                            'QoS': {
                                                'protocol': 'tcp',
                                                'tos': 72,
                                                'src_ip': '192.168.1.0/24',
                                                'dst_ip': '10.0.0.0/8',
                                                'min_rate': '1Mbps',
                                                'max_rate': '10Mbps',
                                            },
                                        }
                                    }
                                }
                            }
                        },
                        'responses': {
                            '201': {'description': 'Intent applied successfully', 'content': {'application/json': {'schema': {'type': 'object'}}}},
                            '400': {'description': 'Invalid request', 'content': {'application/json': {'schema': {'type': 'object', 'properties': {'error': {'type': 'string'}}}}}},
                        }
                    }
                },
                '/ibn/intents/{intent_id}': {
                    'get': {
                        'tags': ['Intents'],
                        'summary': 'Get a specific intent',
                        'parameters': [{'name': 'intent_id', 'in': 'path', 'required': True, 'schema': {'type': 'string'}}],
                        'responses': {
                            '200': {'description': 'Intent details', 'content': {'application/json': {'schema': {'type': 'object'}}}},
                            '404': {'description': 'Intent not found'},
                        }
                    },
                    'delete': {
                        'tags': ['Intents'],
                        'summary': 'Delete an intent and its rules',
                        'parameters': [{'name': 'intent_id', 'in': 'path', 'required': True, 'schema': {'type': 'string'}}],
                        'responses': {
                            '200': {'description': 'Intent deleted', 'content': {'application/json': {'schema': {'type': 'object'}}}},
                            '404': {'description': 'Intent not found'},
                        }
                    }
                },
                '/ibn/rules/acl': {
                    'get': {
                        'tags': ['Rules'],
                        'summary': 'List all active ACL flow rules with hit counts',
                        'responses': {
                            '200': {'description': 'ACL rules', 'content': {'application/json': {'schema': {
                                'type': 'object',
                                'properties': {'acl_rules': {'type': 'array', 'items': {'type': 'object'}}}
                            }}}}
                        }
                    }
                },
                '/ibn/rules/qos': {
                    'get': {
                        'tags': ['Rules'],
                        'summary': 'List all active QoS flow rules with hit counts',
                        'responses': {
                            '200': {'description': 'QoS rules', 'content': {'application/json': {'schema': {
                                'type': 'object',
                                'properties': {'qos_rules': {'type': 'array', 'items': {'type': 'object'}}}
                            }}}}
                        }
                    }
                },
                '/ibn/stats/flows/{dpid}': {
                    'get': {
                        'tags': ['Stats'],
                        'summary': 'Flow statistics for a switch',
                        'parameters': [{'name': 'dpid', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                        'responses': {
                            '200': {'description': 'Flow stats', 'content': {'application/json': {'schema': {'type': 'object'}}}},
                            '400': {'description': 'Invalid dpid'},
                            '404': {'description': 'Switch not found'},
                        }
                    }
                },
                '/ibn/stats/ports/{dpid}': {
                    'get': {
                        'tags': ['Stats'],
                        'summary': 'Port statistics for a switch',
                        'parameters': [{'name': 'dpid', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
                        'responses': {
                            '200': {'description': 'Port stats', 'content': {'application/json': {'schema': {'type': 'object'}}}},
                            '400': {'description': 'Invalid dpid'},
                            '404': {'description': 'Switch not found'},
                        }
                    }
                },
                '/ibn/endpoints': {
                    'get': {
                        'tags': ['System'],
                        'summary': 'List all available API endpoints',
                        'responses': {
                            '200': {'description': 'Endpoint listing', 'content': {'application/json': {'schema': {'type': 'object'}}}}
                        }
                    }
                },
            }
        }
        return self._json_response(spec)

    @route('ibn', ibn_url_base + '/ui', methods=['GET'])
    def swagger_ui(self, req, **kwargs):
        html = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>IBN Controller API</title>
    <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
    <style>
        html { box-sizing: border-box; overflow-y: scroll; }
        *, *:before, *:after { box-sizing: inherit; }
        body { margin: 0; background: #fafafa; }
    </style>
</head>
<body>
    <div id="swagger-ui"></div>
    <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
    <script>
        SwaggerUIBundle({
            url: window.location.origin + "/ibn/openapi",
            dom_id: "#swagger-ui",
            presets: [
                SwaggerUIBundle.presets.apis,
                SwaggerUIBundle.SwaggerUIStandalonePreset
            ],
            layout: "BaseLayout",
            deepLinking: true,
            defaultModelsExpandDepth: -1,
        });
    </script>
</body>
</html>'''
        return Response(content_type='text/html', text=html)

    # --- Helpers ---

    def _parse_dpid(self, dpid_str):
        try:
            return int(dpid_str)
        except (ValueError, TypeError):
            return None

    def _json_response(self, data, status=200):
        body = json.dumps(data, default=str)
        return Response(
            content_type='application/json',
            text=body,
            status=status,
        )

    def _error_response(self, status, message):
        body = json.dumps({'error': message})
        return Response(
            content_type='application/json',
            text=body,
            status=status,
        )
