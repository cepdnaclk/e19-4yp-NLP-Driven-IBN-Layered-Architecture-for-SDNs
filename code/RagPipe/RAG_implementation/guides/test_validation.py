"""
Validation Testing and Demonstration

This script demonstrates the validation capabilities of the RAG pipeline.
Test various scenarios including valid configs, invalid configs, and edge cases.
"""

import json
import logging
from datetime import datetime, timedelta
from config_validator import ConfigValidator, validate_and_fix, extract_json_from_response

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Test cases
TEST_CASES = {
    "valid_full_config": {
        "intent": "Block all UDP traffic from 192.168.1.1 to 192.168.1.0/24 between 9AM-5PM",
        "config": {
            "intent_id": "INT-20240412120000",
            "timestamp": datetime.now().isoformat(),
            "user_role": "admin",
            "QOS": {
                "application": "Web Browsing",
                "protocol": "HTTP",
                "latency": "50ms",
                "bandwidth": "10Mbps",
                "jitter": "30ms",
                "priority": "high",
                "time_constraints": {
                    "start": "09:00",
                    "end": "17:00",
                    "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
                }
            },
            "ACL": {
                "rules": [
                    {
                        "action": "deny",
                        "source_ip": "192.168.1.1",
                        "destination_ip": "192.168.1.0/24",
                        "source_port": "any",
                        "destination_port": "any",
                        "protocols": ["UDP"]
                    }
                ],
                "schedule": {
                    "start": datetime.now().isoformat(),
                    "end": (datetime.now() + timedelta(hours=1)).isoformat()
                }
            },
            "LOGS": {
                "filters": [
                    {
                        "hosts": "192.168.1.1",
                        "ports": "any",
                        "application": "UDP Traffic",
                        "time_window": "5min"
                    }
                ]
            }
        }
    },
    
    "valid_minimal_config": {
        "intent": "Allow HTTP traffic",
        "config": {
            "intent_id": "INT-20240412130000",
            "timestamp": datetime.now().isoformat(),
            "QOS": {},
            "ACL": {},
            "LOGS": {}
        }
    },
    
    "invalid_missing_required": {
        "intent": "Missing timestamp",
        "config": {
            "intent_id": "INT-20240412140000",
            # Missing timestamp - should fail
        }
    },
    
    "invalid_bad_ip": {
        "intent": "Invalid IP address",
        "config": {
            "intent_id": "INT-20240412150000",
            "timestamp": datetime.now().isoformat(),
            "ACL": {
                "rules": [
                    {
                        "action": "deny",
                        "source_ip": "999.999.999.999",  # Invalid IP
                        "protocols": ["UDP"]
                    }
                ]
            }
        }
    },
    
    "invalid_bad_port": {
        "intent": "Invalid port number",
        "config": {
            "intent_id": "INT-20240412160000",
            "timestamp": datetime.now().isoformat(),
            "ACL": {
                "rules": [
                    {
                        "action": "allow",
                        "destination_port": "99999",  # Port out of range
                        "protocols": ["TCP"]
                    }
                ]
            }
        }
    },
    
    "invalid_bad_timestamp": {
        "intent": "Invalid timestamp format",
        "config": {
            "intent_id": "INT-20240412170000",
            "timestamp": "12/04/2024 14:30",  # Invalid format
        }
    },
    
    "invalid_bad_action": {
        "intent": "Invalid ACL action",
        "config": {
            "intent_id": "INT-20240412180000",
            "timestamp": datetime.now().isoformat(),
            "ACL": {
                "rules": [
                    {
                        "action": "block",  # Should be 'allow' or 'deny'
                        "protocols": ["TCP"]
                    }
                ]
            }
        }
    },
    
    "invalid_bad_time_unit": {
        "intent": "Invalid time unit",
        "config": {
            "intent_id": "INT-20240412190000",
            "timestamp": datetime.now().isoformat(),
            "QOS": {
                "latency": "50 milliseconds"  # Should be "50ms"
            }
        }
    },
    
    "valid_port_range": {
        "intent": "Allow TCP port range",
        "config": {
            "intent_id": "INT-20240412200000",
            "timestamp": datetime.now().isoformat(),
            "ACL": {
                "rules": [
                    {
                        "action": "allow",
                        "destination_port": "80-443",  # Port range
                        "protocols": ["TCP"]
                    }
                ]
            }
        }
    },
    
    "valid_bandwidth_formats": {
        "intent": "Various bandwidth formats",
        "config": {
            "intent_id": "INT-20240412210000",
            "timestamp": datetime.now().isoformat(),
            "QOS": {
                "bandwidth": "100Mbps"
            }
        }
    }
}

# LLM Response samples
LLM_RESPONSES = {
    "valid_json_with_markdown": """
Based on the user intent, here's the recommended configuration:

```json
{
    "intent": "Block all UDP traffic from 192.168.1.1",
    "config": {
        "intent_id": "INT-20240412120000",
        "timestamp": "2024-04-12T12:00:00",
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
```
""",
    
    "invalid_malformed_json": """
Here's the configuration:

```json
{
    "intent": "Test",
    "config": {
        "intent_id": "INT-123",
        "timestamp": "invalid-date"
        // Missing closing bracket
}
```
""",
    
    "no_json": """
The user wants to block UDP traffic. This is a good security practice.
However, I cannot provide a JSON output at this time.
""",
    
    "json_without_markdown": """
{
    "intent": "Allow HTTP traffic",
    "config": {
        "intent_id": "INT-20240412120000",
        "timestamp": "2024-04-12T12:00:00Z"
    }
}
"""
}


def run_config_validation_tests():
    """Run validation tests on various configurations"""
    print("\n" + "="*80)
    print("CONFIG VALIDATION TESTS")
    print("="*80 + "\n")
    
    validator = ConfigValidator()
    
    for test_name, config in TEST_CASES.items():
        print(f"\n{'-'*80}")
        print(f"Test: {test_name}")
        print(f"{'-'*80}")
        
        is_valid, result = validator.validate(config)
        
        print(f"Valid: {is_valid}")
        print(f"Errors: {result['error_count']}")
        print(f"Warnings: {result['warning_count']}")
        
        if result['errors']:
            print("\nErrors:")
            for error in result['errors']:
                print(f"  ✗ {error}")
        
        if result['warnings']:
            print("\nWarnings:")
            for warning in result['warnings']:
                print(f"  ⚠ {warning}")
        
        print(f"\nConfig Summary: {result['config_summary']}")


def run_json_extraction_tests():
    """Test JSON extraction from various LLM response formats"""
    print("\n" + "="*80)
    print("JSON EXTRACTION TESTS")
    print("="*80 + "\n")
    
    for test_name, response in LLM_RESPONSES.items():
        print(f"\n{'-'*80}")
        print(f"Test: {test_name}")
        print(f"{'-'*80}")
        
        is_valid, config, validation_result = validate_and_fix(response)
        
        print(f"Extraction Success: {config is not None}")
        print(f"Validation Valid: {is_valid}")
        
        if config:
            print(f"Config Intent: {config.get('intent', 'N/A')}")
        
        if validation_result['errors']:
            print("Validation Errors:")
            for error in validation_result['errors'][:3]:
                print(f"  ✗ {error}")


def run_end_to_end_test():
    """End-to-end test: LLM response -> extraction -> validation"""
    print("\n" + "="*80)
    print("END-TO-END TESTS")
    print("="*80 + "\n")
    
    test_response = LLM_RESPONSES["valid_json_with_markdown"]
    
    print("Step 1: Extract JSON from response...")
    config = extract_json_from_response(test_response)
    print(f"  Extracted: {config is not None}")
    
    if config:
        print("\nStep 2: Validate extracted config...")
        validator = ConfigValidator()
        is_valid, result = validator.validate(config)
        
        print(f"  Valid: {is_valid}")
        print(f"  Errors: {result['error_count']}")
        print(f"  Warnings: {result['warning_count']}")
        
        if is_valid:
            print("  ✓ Configuration is valid and ready for deployment!")
        else:
            print("  ✗ Configuration has issues that need to be fixed")


def run_performance_test():
    """Test validation performance"""
    print("\n" + "="*80)
    print("PERFORMANCE TEST")
    print("="*80 + "\n")
    
    import time
    
    config = TEST_CASES["valid_full_config"]
    validator = ConfigValidator()
    
    num_iterations = 100
    
    start_time = time.time()
    for _ in range(num_iterations):
        validator.validate(config)
    end_time = time.time()
    
    total_time = end_time - start_time
    avg_time = (total_time / num_iterations) * 1000  # Convert to ms
    
    print(f"Validations: {num_iterations}")
    print(f"Total Time: {total_time:.4f}s")
    print(f"Average Time: {avg_time:.2f}ms")
    print(f"Throughput: {num_iterations/total_time:.0f} validations/sec")


if __name__ == "__main__":
    # Run all tests
    run_config_validation_tests()
    run_json_extraction_tests()
    run_end_to_end_test()
    run_performance_test()
    
    print("\n" + "="*80)
    print("VALIDATION TESTING COMPLETE")
    print("="*80 + "\n")
