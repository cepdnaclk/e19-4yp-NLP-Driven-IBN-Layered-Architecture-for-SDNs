"""
Configuration Validator for Network Policy RAG Pipeline

Validates generated network policy configurations against schema and business rules.
Detects hallucinations, invalid outputs, and ensures compliance with network policies.
"""

import json
import re
import logging
from typing import Dict, Any, Tuple, List, Optional
from datetime import datetime
from ipaddress import ip_address, ip_network
import json as json_lib

logger = logging.getLogger(__name__)

# Define the expected JSON schema
CONFIG_SCHEMA = {
    "required_fields": ["intent", "config"],
    "config_required_fields": ["intent_id", "timestamp"],
    "config_optional_fields": ["user_role", "QOS", "ACL", "LOGS"],
    "valid_actions": ["allow", "deny"],
    "valid_protocols": ["TCP", "UDP", "ICMP", "HTTP", "HTTPS", "SSH", "FTP", "DNS", "DHCP", "IP"],
    "valid_priorities": ["low", "medium", "high", "critical"],
    "valid_user_roles": ["admin", "user", "guest"],
    "timestamp_format": "%Y-%m-%dT%H:%M:%S"
}


class ConfigValidationError(Exception):
    """Custom exception for configuration validation errors"""
    pass


class ConfigValidator:
    """Validates network policy configurations"""
    
    def __init__(self):
        self.errors = []
        self.warnings = []
    
    def validate(self, config: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Main validation method
        
        Args:
            config: Configuration dictionary to validate
            
        Returns:
            Tuple of (is_valid, validation_result)
        """
        self.errors = []
        self.warnings = []
        
        try:
            # Check if config is a dictionary
            if not isinstance(config, dict):
                self.errors.append("Configuration must be a dictionary")
                return False, self._build_result(config)
            
            # Validate top-level structure
            self._validate_top_level(config)
            
            # Validate intent field
            if "intent" in config:
                self._validate_intent(config["intent"])
            
            # Validate config object
            if "config" in config:
                self._validate_config_object(config["config"])
            
            is_valid = len(self.errors) == 0
            result = self._build_result(config, is_valid)
            
            return is_valid, result
            
        except Exception as e:
            logger.error(f"Unexpected validation error: {str(e)}")
            self.errors.append(f"Validation error: {str(e)}")
            return False, self._build_result(config, False)
    
    def _validate_top_level(self, config: Dict[str, Any]):
        """Validate top-level required fields"""
        for field in CONFIG_SCHEMA["required_fields"]:
            if field not in config:
                self.errors.append(f"Missing required field: '{field}'")
    
    def _validate_intent(self, intent: Any):
        """Validate intent field"""
        if not isinstance(intent, str):
            self.errors.append(f"Intent must be a string, got {type(intent).__name__}")
        elif len(intent.strip()) == 0:
            self.errors.append("Intent cannot be empty")
        elif len(intent) > 1000:
            self.warnings.append("Intent is very long (>1000 chars)")
    
    def _validate_config_object(self, config: Dict[str, Any]):
        """Validate the config object"""
        if not isinstance(config, dict):
            self.errors.append(f"Config must be a dictionary, got {type(config).__name__}")
            return
        
        # Check required fields
        for field in CONFIG_SCHEMA["config_required_fields"]:
            if field not in config:
                self.errors.append(f"Missing required config field: '{field}'")
        
        # Validate intent_id
        if "intent_id" in config:
            self._validate_intent_id(config["intent_id"])
        
        # Validate timestamp
        if "timestamp" in config:
            self._validate_timestamp(config["timestamp"])
        
        # Validate user_role if present
        if "user_role" in config and config["user_role"]:
            self._validate_user_role(config["user_role"])
        
        # Validate QOS section if present
        if "QOS" in config and config["QOS"]:
            self._validate_qos(config["QOS"])
        
        # Validate ACL section if present
        if "ACL" in config and config["ACL"]:
            self._validate_acl(config["ACL"])
        
        # Validate LOGS section if present
        if "LOGS" in config and config["LOGS"]:
            self._validate_logs(config["LOGS"])
    
    def _validate_intent_id(self, intent_id: Any):
        """Validate intent_id format"""
        if not isinstance(intent_id, str):
            self.errors.append(f"intent_id must be a string, got {type(intent_id).__name__}")
            return
        
        if len(intent_id.strip()) == 0:
            self.errors.append("intent_id cannot be empty")
        
        # Check format (should be like INT-YYYYMMDDHHMMSS or UUID-based)
        if not re.match(r'^(INT-|INTENT-)', intent_id):
            self.warnings.append(f"intent_id '{intent_id}' should follow format INT-YYYYMMDDHHMMSS or INTENT-*")
    
    def _validate_timestamp(self, timestamp: Any):
        """Validate timestamp format"""
        if not isinstance(timestamp, str):
            self.errors.append(f"timestamp must be a string, got {type(timestamp).__name__}")
            return
        
        try:
            # Try to parse ISO format timestamp
            datetime.fromisoformat(timestamp)
        except ValueError:
            self.errors.append(f"timestamp '{timestamp}' must be in ISO format (YYYY-MM-DDTHH:MM:SS)")
    
    def _validate_user_role(self, user_role: Any):
        """Validate user_role"""
        if not isinstance(user_role, str):
            self.errors.append(f"user_role must be a string, got {type(user_role).__name__}")
        elif user_role not in CONFIG_SCHEMA["valid_user_roles"]:
            self.warnings.append(f"user_role '{user_role}' is not in standard list: {CONFIG_SCHEMA['valid_user_roles']}")
    
    def _validate_qos(self, qos: Any):
        """Validate QOS section"""
        if not isinstance(qos, dict):
            self.errors.append(f"QOS must be a dictionary, got {type(qos).__name__}")
            return
        
        # Validate application
        if "application" in qos and qos["application"]:
            if not isinstance(qos["application"], str):
                self.errors.append(f"QOS.application must be a string")
        
        # Validate protocol
        if "protocol" in qos and qos["protocol"]:
            self._validate_protocol_field(qos["protocol"])
        
        # Validate latency format (should be like "50ms")
        if "latency" in qos and qos["latency"]:
            self._validate_time_unit(qos["latency"], "latency")
        
        # Validate bandwidth format (should be like "5Mbps")
        if "bandwidth" in qos and qos["bandwidth"]:
            self._validate_bandwidth(qos["bandwidth"])
        
        # Validate jitter format
        if "jitter" in qos and qos["jitter"]:
            self._validate_time_unit(qos["jitter"], "jitter")
        
        # Validate priority
        if "priority" in qos and qos["priority"]:
            if qos["priority"] not in CONFIG_SCHEMA["valid_priorities"]:
                self.warnings.append(f"Priority '{qos['priority']}' not in standard list: {CONFIG_SCHEMA['valid_priorities']}")
        
        # Validate time_constraints
        if "time_constraints" in qos and qos["time_constraints"]:
            self._validate_time_constraints(qos["time_constraints"])
    
    def _validate_protocol_field(self, protocol: Any):
        """Validate protocol field"""
        if isinstance(protocol, str):
            if protocol.upper() not in CONFIG_SCHEMA["valid_protocols"]:
                self.warnings.append(f"Protocol '{protocol}' not in standard list: {CONFIG_SCHEMA['valid_protocols']}")
        elif isinstance(protocol, list):
            for p in protocol:
                if not isinstance(p, str) or p.upper() not in CONFIG_SCHEMA["valid_protocols"]:
                    self.warnings.append(f"Protocol '{p}' not in standard list")
        else:
            self.errors.append(f"protocol must be string or list, got {type(protocol).__name__}")
    
    def _validate_time_unit(self, value: Any, field_name: str):
        """Validate time unit fields (latency, jitter, etc.)"""
        if not isinstance(value, str):
            self.errors.append(f"{field_name} must be a string, got {type(value).__name__}")
            return
        
        if not re.match(r'^\d+(\.\d+)?(ms|s|m|h)$', value):
            self.errors.append(f"{field_name} '{value}' must be in format like '50ms', '2s', '1m'")
    
    def _validate_bandwidth(self, bandwidth: Any):
        """Validate bandwidth format"""
        if not isinstance(bandwidth, str):
            self.errors.append(f"bandwidth must be a string, got {type(bandwidth).__name__}")
            return
        
        if not re.match(r'^\d+(\.\d+)?(bps|Kbps|Mbps|Gbps)$', bandwidth):
            self.errors.append(f"bandwidth '{bandwidth}' must be in format like '5Mbps', '100Kbps'")
    
    def _validate_time_constraints(self, constraints: Any):
        """Validate time constraints"""
        if not isinstance(constraints, dict):
            self.errors.append(f"time_constraints must be a dictionary")
            return
        
        # Validate start and end times
        for field in ["start", "end"]:
            if field in constraints and constraints[field]:
                if not isinstance(constraints[field], str):
                    self.errors.append(f"time_constraints.{field} must be a string")
        
        # Validate days array
        if "days" in constraints and constraints["days"]:
            if not isinstance(constraints["days"], list):
                self.errors.append(f"time_constraints.days must be an array")
            else:
                valid_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "Today"}
                for day in constraints["days"]:
                    if not isinstance(day, str) or day not in valid_days:
                        self.warnings.append(f"Day '{day}' not recognized. Valid days: {valid_days}")
    
    def _validate_acl(self, acl: Any):
        """Validate ACL section"""
        if not isinstance(acl, dict):
            self.errors.append(f"ACL must be a dictionary, got {type(acl).__name__}")
            return
        
        # Validate rules array
        if "rules" in acl and acl["rules"]:
            if not isinstance(acl["rules"], list):
                self.errors.append(f"ACL.rules must be an array")
            else:
                for idx, rule in enumerate(acl["rules"]):
                    self._validate_acl_rule(rule, idx)
        
        # Validate schedule
        if "schedule" in acl and acl["schedule"]:
            if isinstance(acl["schedule"], dict):
                for field in ["start", "end"]:
                    if field in acl["schedule"] and acl["schedule"][field]:
                        if not isinstance(acl["schedule"][field], str):
                            self.errors.append(f"ACL.schedule.{field} must be a string")
    
    def _validate_acl_rule(self, rule: Any, index: int):
        """Validate individual ACL rule"""
        if not isinstance(rule, dict):
            self.errors.append(f"ACL.rules[{index}] must be a dictionary")
            return
        
        # Validate action
        if "action" in rule and rule["action"]:
            if rule["action"].lower() not in CONFIG_SCHEMA["valid_actions"]:
                self.errors.append(f"ACL.rules[{index}].action '{rule['action']}' must be 'allow' or 'deny'")
        
        # Validate IP addresses
        if "source_ip" in rule and rule["source_ip"] and rule["source_ip"] != "0.0.0.0/0":
            self._validate_ip_address(rule["source_ip"], f"ACL.rules[{index}].source_ip")
        
        if "destination_ip" in rule and rule["destination_ip"] and rule["destination_ip"] != "0.0.0.0/0":
            self._validate_ip_address(rule["destination_ip"], f"ACL.rules[{index}].destination_ip")
        
        # Validate ports
        if "source_port" in rule and rule["source_port"]:
            self._validate_port(rule["source_port"], f"ACL.rules[{index}].source_port")
        
        if "destination_port" in rule and rule["destination_port"]:
            self._validate_port(rule["destination_port"], f"ACL.rules[{index}].destination_port")
        
        # Validate protocols
        if "protocols" in rule and rule["protocols"]:
            if not isinstance(rule["protocols"], list):
                self.errors.append(f"ACL.rules[{index}].protocols must be an array")
            else:
                for protocol in rule["protocols"]:
                    if not isinstance(protocol, str) or protocol.upper() not in CONFIG_SCHEMA["valid_protocols"]:
                        self.warnings.append(f"ACL.rules[{index}] protocol '{protocol}' not in standard list")
    
    def _validate_ip_address(self, ip: Any, field_name: str):
        """Validate IP address or CIDR notation"""
        if not isinstance(ip, str):
            self.errors.append(f"{field_name} must be a string")
            return
        
        try:
            if "/" in ip:
                ip_network(ip, strict=False)
            else:
                ip_address(ip)
        except ValueError:
            self.errors.append(f"{field_name} '{ip}' is not a valid IP address or CIDR notation")
    
    def _validate_port(self, port: Any, field_name: str):
        """Validate port number or range"""
        if isinstance(port, str):
            if port.lower() == "any":
                return
            
            # Check for port range (e.g., "80-443")
            if "-" in port:
                parts = port.split("-")
                if len(parts) != 2:
                    self.errors.append(f"{field_name} '{port}' invalid port range")
                    return
                for part in parts:
                    try:
                        p = int(part)
                        if not (0 <= p <= 65535):
                            self.errors.append(f"{field_name} port {p} out of range (0-65535)")
                    except ValueError:
                        self.errors.append(f"{field_name} '{part}' is not a valid port number")
            else:
                try:
                    p = int(port)
                    if not (0 <= p <= 65535):
                        self.errors.append(f"{field_name} port {p} out of range (0-65535)")
                except ValueError:
                    self.errors.append(f"{field_name} '{port}' is not a valid port number")
        
        elif isinstance(port, int):
            if not (0 <= port <= 65535):
                self.errors.append(f"{field_name} port {port} out of range (0-65535)")
        
        elif isinstance(port, list):
            for p in port:
                self._validate_port(p, field_name)
        else:
            self.errors.append(f"{field_name} must be string, integer, or array")
    
    def _validate_logs(self, logs: Any):
        """Validate LOGS section"""
        if not isinstance(logs, dict):
            self.errors.append(f"LOGS must be a dictionary, got {type(logs).__name__}")
            return
        
        if "filters" in logs and logs["filters"]:
            if not isinstance(logs["filters"], list):
                self.errors.append(f"LOGS.filters must be an array")
            else:
                for idx, filter_item in enumerate(logs["filters"]):
                    if not isinstance(filter_item, dict):
                        self.errors.append(f"LOGS.filters[{idx}] must be a dictionary")
                    else:
                        # Validate individual filter fields
                        if "hosts" in filter_item and filter_item["hosts"] and filter_item["hosts"] != "any":
                            self._validate_ip_address(filter_item["hosts"], f"LOGS.filters[{idx}].hosts")
                        
                        if "ports" in filter_item and filter_item["ports"]:
                            self._validate_port(filter_item["ports"], f"LOGS.filters[{idx}].ports")
                        
                        if "time_window" in filter_item and filter_item["time_window"]:
                            self._validate_time_unit(filter_item["time_window"], "time_window")
    
    def _build_result(self, config: Dict[str, Any], is_valid: bool = False) -> Dict[str, Any]:
        """Build validation result dictionary"""
        return {
            "is_valid": is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "config_summary": {
                "has_intent": "intent" in config,
                "has_config": "config" in config,
                "has_qos": "config" in config and "QOS" in config.get("config", {}),
                "has_acl": "config" in config and "ACL" in config.get("config", {}),
                "has_logs": "config" in config and "LOGS" in config.get("config", {}),
            }
        }


def extract_json_from_response(response_text: str) -> Optional[Dict[str, Any]]:
    """
    Extract JSON from LLM response, handling markdown code blocks and explanations
    
    Args:
        response_text: Raw response from LLM
        
    Returns:
        Parsed JSON dictionary or None if extraction fails
    """
    try:
        # Try to find JSON in markdown code blocks
        json_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
        match = re.search(json_pattern, response_text, re.DOTALL)
        
        if match:
            json_str = match.group(1).strip()
        else:
            # Try to find raw JSON
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
            else:
                logger.warning("No JSON found in response")
                return None
        
        # Parse JSON
        config = json.loads(json_str)
        return config
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON from response: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error extracting JSON: {str(e)}")
        return None


def validate_and_fix(response_text: str) -> Tuple[bool, Optional[Dict[str, Any]], Dict[str, Any]]:
    """
    Extract JSON from response, validate it, and provide detailed feedback
    
    Args:
        response_text: Raw response from LLM
        
    Returns:
        Tuple of (is_valid, config, validation_result)
    """
    # Extract JSON
    config = extract_json_from_response(response_text)
    
    if config is None:
        return False, None, {
            "is_valid": False,
            "errors": ["Failed to extract JSON from response"],
            "warnings": [],
            "error_count": 1,
            "warning_count": 0,
        }
    
    # Validate extracted JSON
    validator = ConfigValidator()
    is_valid, validation_result = validator.validate(config)
    
    return is_valid, config, validation_result


if __name__ == "__main__":
    # Example usage
    test_config = {
        "intent": "Block all UDP traffic from 192.168.1.1",
        "config": {
            "intent_id": "INT-20240412120000",
            "timestamp": datetime.now().isoformat(),
            "user_role": "admin",
            "QOS": {
                "application": "Video Streaming",
                "latency": "50ms",
                "priority": "high"
            },
            "ACL": {
                "rules": [
                    {
                        "action": "deny",
                        "source_ip": "192.168.1.1",
                        "protocols": ["UDP"]
                    }
                ]
            }
        }
    }
    
    validator = ConfigValidator()
    is_valid, result = validator.validate(test_config)
    
    print(f"Valid: {is_valid}")
    print(f"Errors: {result['errors']}")
    print(f"Warnings: {result['warnings']}")
    print(json.dumps(result, indent=2))
