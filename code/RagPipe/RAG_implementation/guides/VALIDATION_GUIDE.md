# Output Validation Guide

## Overview

The RAG pipeline now includes comprehensive **output validation** to ensure generated network policy configurations are:

- **Schema-compliant**: Matches the expected JSON structure
- **Type-safe**: All fields have correct data types
- **Business-rule compliant**: IPs, ports, timestamps follow proper formats
- **Hallucination-free**: Detects when the LLM generates invalid or nonsensical configs

## Components

### 1. ConfigValidator Class

Main validator that checks configurations against the schema.

```python
from config_validator import ConfigValidator

validator = ConfigValidator()
is_valid, result = validator.validate(config)

if is_valid:
    print("✓ Configuration is valid!")
    print(f"  Config has QOS: {result['config_summary']['has_qos']}")
    print(f"  Config has ACL: {result['config_summary']['has_acl']}")
else:
    print("✗ Configuration has issues:")
    for error in result['errors']:
        print(f"  - {error}")
```

### 2. JSON Extraction Function

Extracts JSON from LLM responses that may contain markdown, explanations, etc.

````python
from config_validator import extract_json_from_response

response = """
Here's the recommended configuration:

```json
{
    "intent": "...",
    "config": {...}
}
````

"""

config = extract_json_from_response(response)

````

### 3. End-to-End Validation

Complete pipeline: extract JSON → validate → provide feedback

```python
from config_validator import validate_and_fix

is_valid, config, validation_result = validate_and_fix(raw_llm_response)

if not is_valid:
    print(f"Validation failed with {len(validation_result['errors'])} errors:")
    for error in validation_result['errors']:
        print(f"  ✗ {error}")
````

## Validation Rules

### Required Fields

```
Top-level:
  ✓ intent (string)
  ✓ config (object)

Config object:
  ✓ intent_id (string)
  ✓ timestamp (ISO format)
```

### Optional Sections

```
config.QOS:
  - application (string)
  - protocol (string or array)
  - latency (time format: 50ms)
  - bandwidth (bandwidth format: 5Mbps)
  - jitter (time format: 30ms)
  - priority (low|medium|high|critical)
  - time_constraints (object with start, end, days)

config.ACL:
  - rules (array of ACL rules)
  - schedule (start, end timestamps)

config.LOGS:
  - filters (array of filter objects)
```

### ACL Rule Validation

```json
{
  "action": "allow|deny", // Required, case-insensitive
  "source_ip": "192.168.1.0/24", // Valid CIDR or IP
  "destination_ip": "192.168.1.1", // Valid CIDR or IP
  "source_port": "1-65535|any", // Port range, single port, or 'any'
  "destination_port": "80|80-443", // Port range or single port
  "protocols": ["TCP", "UDP"] // Array of valid protocols
}
```

### Time Format Validation

```
Latency/Jitter: "50ms", "2s", "1m", "1h"
Bandwidth: "5Mbps", "100Kbps", "1Gbps"
Timestamp: ISO format "2024-04-12T12:00:00"
Days: ["Monday", "Tuesday", ..., "Sunday", "Today"]
```

### IP Address Validation

```
Single IP: 192.168.1.1
CIDR Range: 192.168.1.0/24
Default (any): 0.0.0.0/0
```

### Port Validation

```
Single port: 80, 443, 8080
Port range: 80-443, 1-65535
Any: "any"
Valid range: 0-65535
```

## API Endpoints

### 1. Validate Configuration

```bash
POST /validate
Content-Type: application/json

{
  "intent": "Block UDP traffic from 192.168.1.1",
  "config": {
    "intent_id": "INT-20240412120000",
    "timestamp": "2024-04-12T12:00:00",
    ...
  }
}
```

**Response:**

```json
{
  "is_valid": true,
  "config": { ... },
  "errors": [],
  "warnings": [],
  "error_count": 0,
  "warning_count": 0,
  "config_summary": {
    "has_intent": true,
    "has_config": true,
    "has_qos": true,
    "has_acl": true,
    "has_logs": false
  }
}
```

### 2. Validate Raw LLM Response

````bash
POST /validate-raw
Content-Type: application/json

{
  "message": "Here's the config:\n```json\n{...}\n```"
}
````

Automatically extracts JSON from response and validates.

### 3. Generate with Validation

```bash
POST /chat
Content-Type: application/json

{
  "message": "Block all UDP traffic from 192.168.1.1"
}
```

**Response includes validation:**

```json
{
  "is_valid": true,
  "config": { ... },
  "validation": {
    "errors": [],
    "warnings": []
  },
  "timestamp": "2024-04-12T..."
}
```

## Error Types

### Critical Errors (Fail Validation)

| Error                  | Resolution                                                 |
| ---------------------- | ---------------------------------------------------------- |
| Missing required field | Add the missing field with valid value                     |
| Invalid data type      | Ensure field matches expected type (string, object, array) |
| Invalid IP address     | Use valid IPv4, IPv6, or CIDR notation                     |
| Port out of range      | Use port in range 0-65535                                  |
| Invalid timestamp      | Use ISO format: YYYY-MM-DDTHH:MM:SS                        |
| Invalid time unit      | Use format like "50ms", "2s", "1m"                         |
| Invalid action         | Use "allow" or "deny"                                      |

### Warnings (Don't Fail)

| Warning                       | Impact                              |
| ----------------------------- | ----------------------------------- |
| Non-standard user_role        | May not match your role definitions |
| Unknown protocol              | Check against your protocol list    |
| Unusual time window           | May indicate configuration error    |
| Non-standard intent_id format | Consider formatting                 |

## Integration Example

```python
from rag_v2 import retriever_agent, template_generator_agent, generate_and_validate
from config_validator import validate_and_fix

# Example 1: Use high-level function with automatic retry
is_valid, config, validation = generate_and_validate(
    user_intent="Block UDP traffic from 192.168.1.1",
    context=retrieved_context,
    acl_rules=acl_rules,
    system_timestamp=datetime.now().isoformat(),
    max_retries=3  # Retry up to 3 times if validation fails
)

if is_valid:
    print("✓ Configuration is valid and ready")
    deploy_config(config)
else:
    print("✗ Configuration has issues:")
    for error in validation['errors']:
        print(f"  - {error}")

    # Could request human review or regenerate
    ask_for_review(config, validation['errors'])

# Example 2: Manual validation
is_valid, config, validation = validate_and_fix(raw_llm_response)
```

## Retry Mechanism

The `generate_and_validate()` function automatically retries generation if validation fails:

```python
is_valid, config, validation = generate_and_validate(
    user_intent,
    context,
    acl_rules,
    timestamp,
    max_retries=3  # Default: 3 attempts
)
```

**Process:**

1. Generate config from LLM
2. Extract and validate JSON
3. If valid, return immediately
4. If invalid and retries remaining:
   - Log validation errors
   - Retry with feedback (shows LLM the errors)
5. After max retries, return best attempt with validation errors

## Testing

Run the comprehensive validation test suite:

```bash
python test_validation.py
```

Tests include:

- ✓ Valid full configurations
- ✓ Valid minimal configurations
- ✓ Invalid required fields
- ✓ Invalid IP addresses
- ✓ Invalid port numbers
- ✓ Invalid timestamps
- ✓ Port ranges
- ✓ Various bandwidth formats
- ✓ JSON extraction from different response formats
- ✓ End-to-end pipeline
- ✓ Performance benchmarks

## Configuration Schema

Complete JSON schema reference:

```json
{
  "intent": "<string>",
  "config": {
    "intent_id": "<string>",
    "user_role": "<admin|user|guest>",
    "timestamp": "<ISO datetime>",
    "QOS": {
      "application": "<string>",
      "protocol": "<string|array>",
      "latency": "<time: 50ms>",
      "bandwidth": "<bandwidth: 5Mbps>",
      "jitter": "<time: 30ms>",
      "priority": "<low|medium|high|critical>",
      "time_constraints": {
        "start": "<time>",
        "end": "<time>",
        "days": ["<Monday|...|Sunday|Today>"]
      }
    },
    "ACL": {
      "rules": [
        {
          "action": "<allow|deny>",
          "source_ip": "<IP|CIDR>",
          "destination_ip": "<IP|CIDR>",
          "source_port": "<port|range|any>",
          "destination_port": "<port|range|any>",
          "protocols": ["<TCP|UDP|...>"]
        }
      ],
      "schedule": {
        "start": "<datetime>",
        "end": "<datetime>"
      }
    },
    "LOGS": {
      "filters": [
        {
          "hosts": "<IP|any>",
          "ports": "<port|any>",
          "application": "<string>",
          "time_window": "<time: 5min>"
        }
      ]
    }
  }
}
```

## Performance

- **Validation Speed**: ~0.5ms per config (100+ validations/sec)
- **JSON Extraction**: Handles multiple response formats
- **Memory Usage**: Minimal (~1MB for validator instance)

## Best Practices

1. **Always validate before deployment**: Use validation endpoints before applying configs
2. **Check warnings**: Even "warnings" may indicate configuration issues
3. **Log validation results**: Keep audit trail of validation outcomes
4. **Use retry mechanism**: Let the system retry invalid generations
5. **Monitor hallucinations**: Track configs that fail validation (LLM hallucinations)
6. **Version schemas**: Keep schema versions for config compatibility

## Troubleshooting

### "Failed to extract JSON from response"

- LLM didn't output proper JSON format
- Response was too creative with formatting
- Solution: Improve prompt to enforce JSON format

### "Invalid IP address"

- IP format is wrong (e.g., missing CIDR prefix)
- Solution: Use standard IP or CIDR notation

### "Port out of range"

- Port number > 65535 or < 0
- Solution: Use valid port in range 0-65535

### "Invalid timestamp"

- Not in ISO format
- Solution: Use format like "2024-04-12T12:00:00"

### High retry count

- LLM keeps generating invalid configs
- Solution: Improve prompt, check retrieved context quality
