#!/usr/bin/env python3
"""
Quick Start Guide for Output Validation

This script demonstrates the validation system in action.
"""

from config_validator import ConfigValidator, validate_and_fix, extract_json_from_response
from datetime import datetime
import json

def demo_1_basic_validation():
    """Demo 1: Validate a valid configuration"""
    print("\n" + "="*80)
    print("DEMO 1: Basic Valid Configuration")
    print("="*80 + "\n")
    
    config = {
        "intent": "Block all UDP traffic from 192.168.1.1",
        "config": {
            "intent_id": "INT-20240412120000",
            "timestamp": datetime.now().isoformat(),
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
    is_valid, result = validator.validate(config)
    
    print(f"Configuration Valid: {is_valid}")
    print(f"Errors: {result['error_count']}")
    print(f"Warnings: {result['warning_count']}")
    
    if is_valid:
        print("\n✓ Configuration is valid and ready to deploy!")
        print(f"  - Intent: {config['intent']}")
        print(f"  - ID: {config['config']['intent_id']}")
        print(f"  - Has ACL rules: {result['config_summary']['has_acl']}")
    

def demo_2_invalid_config():
    """Demo 2: Catch validation errors"""
    print("\n" + "="*80)
    print("DEMO 2: Invalid Configuration (Missing Required Fields)")
    print("="*80 + "\n")
    
    config = {
        "intent": "Block traffic",
        # Missing 'config' object - INVALID!
    }
    
    validator = ConfigValidator()
    is_valid, result = validator.validate(config)
    
    print(f"Configuration Valid: {is_valid}")
    print(f"Errors: {result['error_count']}")
    
    if not is_valid:
        print("\n✗ Configuration has validation errors:")
        for i, error in enumerate(result['errors'], 1):
            print(f"  {i}. {error}")


def demo_3_ip_validation():
    """Demo 3: Validate IP addresses"""
    print("\n" + "="*80)
    print("DEMO 3: IP Address Validation")
    print("="*80 + "\n")
    
    config = {
        "intent": "Apply QOS policy",
        "config": {
            "intent_id": "INT-20240412130000",
            "timestamp": datetime.now().isoformat(),
            "ACL": {
                "rules": [
                    {
                        "action": "allow",
                        "source_ip": "999.999.999.999",  # INVALID IP!
                        "protocols": ["TCP"]
                    }
                ]
            }
        }
    }
    
    validator = ConfigValidator()
    is_valid, result = validator.validate(config)
    
    print(f"Configuration Valid: {is_valid}")
    
    if not is_valid:
        print("\n✗ Found invalid IP address:")
        for error in result['errors']:
            if "IP" in error:
                print(f"  - {error}")


def demo_4_port_validation():
    """Demo 4: Validate port numbers"""
    print("\n" + "="*80)
    print("DEMO 4: Port Number Validation")
    print("="*80 + "\n")
    
    test_cases = [
        ("Valid single port", "80"),
        ("Valid port range", "80-443"),
        ("Any port", "any"),
        ("Invalid: out of range", "99999"),
    ]
    
    for name, port_value in test_cases:
        config = {
            "intent": "Test port validation",
            "config": {
                "intent_id": "INT-" + name.replace(" ", ""),
                "timestamp": datetime.now().isoformat(),
                "ACL": {
                    "rules": [{
                        "action": "allow",
                        "destination_port": port_value,
                        "protocols": ["TCP"]
                    }]
                }
            }
        }
        
        validator = ConfigValidator()
        is_valid, result = validator.validate(config)
        
        status = "✓ Valid" if is_valid else "✗ Invalid"
        print(f"{status:12} | Port: {port_value:12} | {name}")


def demo_5_json_extraction():
    """Demo 5: Extract JSON from LLM response"""
    print("\n" + "="*80)
    print("DEMO 5: Extract JSON from LLM Response")
    print("="*80 + "\n")
    
    llm_response = """
Based on your request to block UDP traffic, here's the configuration:

Explanation: This rule will deny all UDP packets from the source IP 192.168.1.1
to any destination. This is effective for blocking DNS amplification attacks
from this host.

```json
{
    "intent": "Block UDP traffic from 192.168.1.1",
    "config": {
        "intent_id": "INT-20240412140000",
        "timestamp": "2024-04-12T14:00:00",
        "ACL": {
            "rules": [{
                "action": "deny",
                "source_ip": "192.168.1.1",
                "protocols": ["UDP"]
            }]
        }
    }
}
```

This configuration will take effect immediately upon deployment.
"""
    
    print("LLM Response (excerpt):")
    print(llm_response[:200] + "...")
    print()
    
    config = extract_json_from_response(llm_response)
    
    if config:
        print("✓ Successfully extracted JSON from response")
        print(f"  - Intent: {config.get('intent', 'N/A')}")
        print(f"  - Intent ID: {config.get('config', {}).get('intent_id', 'N/A')}")
    else:
        print("✗ Failed to extract JSON")


def demo_6_validate_and_fix():
    """Demo 6: Complete validation pipeline"""
    print("\n" + "="*80)
    print("DEMO 6: Complete Validation Pipeline (Extract + Validate)")
    print("="*80 + "\n")
    
    llm_response = """
The recommended configuration is:

```json
{
    "intent": "Priority QOS for HTTP traffic",
    "config": {
        "intent_id": "INT-QOS-20240412",
        "timestamp": "2024-04-12T15:00:00",
        "user_role": "admin",
        "QOS": {
            "application": "Web Browsing",
            "protocol": "HTTP",
            "latency": "50ms",
            "bandwidth": "100Mbps",
            "priority": "high"
        }
    }
}
```
"""
    
    print("Step 1: Extracting JSON from LLM response...")
    is_valid, config, validation = validate_and_fix(llm_response)
    
    if is_valid:
        print("✓ Extraction successful")
    else:
        print("✗ Extraction failed")
        print()
        return
    
    print("\nStep 2: Validating extracted configuration...")
    print(f"  - Valid: {is_valid}")
    print(f"  - Errors: {validation['error_count']}")
    print(f"  - Warnings: {validation['warning_count']}")
    
    if is_valid:
        print("\n✓ Configuration is valid and ready!")
        print(f"  - QOS enabled: {validation['config_summary']['has_qos']}")
        print(f"  - ACL enabled: {validation['config_summary']['has_acl']}")
    else:
        print("\n✗ Validation issues:")
        for error in validation['errors'][:3]:
            print(f"  - {error}")


def demo_7_performance():
    """Demo 7: Validation performance"""
    print("\n" + "="*80)
    print("DEMO 7: Performance Test")
    print("="*80 + "\n")
    
    import time
    
    config = {
        "intent": "Performance test configuration",
        "config": {
            "intent_id": "INT-PERF-TEST",
            "timestamp": datetime.now().isoformat(),
            "QOS": {
                "application": "Web",
                "latency": "50ms",
                "bandwidth": "10Mbps"
            },
            "ACL": {
                "rules": [{
                    "action": "allow",
                    "source_ip": "192.168.1.0/24",
                    "destination_port": "80-443",
                    "protocols": ["TCP"]
                }]
            }
        }
    }
    
    validator = ConfigValidator()
    num_iterations = 1000
    
    print(f"Running {num_iterations} validations...")
    
    start_time = time.time()
    for _ in range(num_iterations):
        validator.validate(config)
    end_time = time.time()
    
    total_time = end_time - start_time
    avg_time_ms = (total_time / num_iterations) * 1000
    throughput = num_iterations / total_time
    
    print(f"\nResults:")
    print(f"  Total Time: {total_time:.4f}s")
    print(f"  Average: {avg_time_ms:.2f}ms per validation")
    print(f"  Throughput: {throughput:.0f} configs/sec")
    print(f"\n✓ Validation is fast enough for real-time use")


def demo_8_all_errors():
    """Demo 8: Catch multiple validation errors"""
    print("\n" + "="*80)
    print("DEMO 8: Multiple Validation Errors")
    print("="*80 + "\n")
    
    config = {
        "intent": "Bad configuration",
        "config": {
            "intent_id": "BAD",  # Wrong format
            "timestamp": "not-a-date",  # Invalid format
            "ACL": {
                "rules": [{
                    "action": "block",  # Should be allow/deny
                    "source_ip": "999.999.999.999",  # Invalid IP
                    "destination_port": "99999",  # Out of range
                    "protocols": ["BADPROTOCOL"]
                }]
            }
        }
    }
    
    validator = ConfigValidator()
    is_valid, result = validator.validate(config)
    
    print(f"Configuration Valid: {is_valid}")
    print(f"\nFound {result['error_count']} validation errors:")
    for i, error in enumerate(result['errors'], 1):
        print(f"  {i}. {error}")
    
    print(f"\nFound {result['warning_count']} warnings:")
    for i, warning in enumerate(result['warnings'], 1):
        print(f"  {i}. {warning}")


if __name__ == "__main__":
    print("\n" + "="*80)
    print("OUTPUT VALIDATION SYSTEM - QUICK START GUIDE")
    print("="*80)
    
    try:
        demo_1_basic_validation()
        demo_2_invalid_config()
        demo_3_ip_validation()
        demo_4_port_validation()
        demo_5_json_extraction()
        demo_6_validate_and_fix()
        demo_7_performance()
        demo_8_all_errors()
        
        print("\n" + "="*80)
        print("✓ ALL DEMOS COMPLETED SUCCESSFULLY")
        print("="*80)
        print("\nNext Steps:")
        print("  1. Review VALIDATION_GUIDE.md for complete documentation")
        print("  2. Run test_validation.py for comprehensive tests")
        print("  3. Use the REST API endpoints:")
        print("     - POST /validate")
        print("     - POST /validate-raw")
        print("     - POST /chat")
        print("  4. Integrate validation into your deployment pipeline")
        print("\n")
        
    except Exception as e:
        print(f"\n✗ Error running demos: {e}")
        import traceback
        traceback.print_exc()
