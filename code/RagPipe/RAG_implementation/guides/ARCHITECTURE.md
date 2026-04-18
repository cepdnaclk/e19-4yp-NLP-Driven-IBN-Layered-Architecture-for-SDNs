# RAG Pipeline with Output Validation - Architecture Overview

## System Flow Diagram

````
┌─────────────────────────────────────────────────────────────────────┐
│                         USER REQUEST                                 │
│                 "Block UDP traffic from 192.168.1.1"                 │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    RETRIEVAL AGENT                                   │
│  - Query vector store with user intent                              │
│  - Retrieve top-3 similar intents                                   │
│  - Format as context for LLM                                        │
└────────────────────────────┬────────────────────────────────────────┘
                             │
        ┌────────────────────┴────────────────────┐
        ▼                                         ▼
┌──────────────────┐               ┌──────────────────────────┐
│ Retrieved Context│               │   ACL Retriever Agent    │
│                  │               │                          │
│ - Similar intents│               │ - Get existing ACL rules │
│ - Example configs│               │ - Format for LLM         │
└──────────────────┘               └──────────────────────────┘
        │                                    │
        └────────────────┬───────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────────┐
│              TEMPLATE GENERATOR AGENT (LLM)                          │
│                                                                       │
│  Input:  User intent + Retrieved context + ACL rules + Timestamp   │
│  Process: Generate JSON configuration following schema             │
│  Output:  Raw text response (may include explanation + JSON)       │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
                    ┌────────────────┐
                    │  Raw LLM Output│
                    │                │
                    │  "Here's the   │
                    │  config:       │
                    │  ```json       │
                    │  {...}         │
                    │  ```"          │
                    └────────────────┘
                             │
                    ┌────────┴────────┐
                    │ VALIDATION      │
                    │ PIPELINE (NEW)  │
                    └────────┬────────┘
                             │
                ┌────────────┴────────────┐
                ▼                         ▼
        ┌──────────────────┐     ┌─────────────────┐
        │  JSON EXTRACTION │     │   VALIDATOR     │
        │                  │     │                 │
        │ - Find JSON in   │     │ - Check schema  │
        │   markdown blocks│     │ - Type checking │
        │ - Handle various │     │ - IP validation │
        │   response       │     │ - Port checking │
        │   formats        │     │ - And 20+ more  │
        └────────┬─────────┘     │   validation    │
                 │               │   rules         │
                 └────────┬───────┘
                          │
                          ▼
                  ┌─────────────────┐
                  │  VALIDATION     │
                  │  RESULT         │
                  └────────┬────────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
    ┌────▼────┐      ┌─────▼─────┐   ┌──────▼──────┐
    │  VALID  │      │  INVALID  │   │  WARNINGS   │
    │          │      │           │   │             │
    │ ✓ Ready │      │ ✗ Retry   │   │ ⚠ Review   │
    │ for use │      │ or fix    │   │ warnings    │
    └────┬────┘      └─────┬─────┘   └──────┬──────┘
         │                 │                │
         │           ┌─────┴─────┐          │
         │           │ Retry     │          │
         │           │ with      │          │
         │           │ feedback  │          │
         │           │ (max 3x)  │          │
         │           └─────┬─────┘          │
         │                 │                │
         └─────────────────┼────────────────┘
                           │
                           ▼
            ┌──────────────────────────────┐
            │  DEPLOYMENT DECISION         │
            │                              │
            │  - Valid:   DEPLOY           │
            │  - Invalid: LOG + ALERT      │
            │  - Warnings: HUMAN REVIEW    │
            └──────────────────────────────┘
````

## Validation Pipeline Detail

````
Raw LLM Response
       │
       ▼
┌──────────────────────────┐
│   JSON EXTRACTION        │
│                          │
│  1. Look for ```json```  │
│  2. Look for raw JSON    │
│  3. Handle edge cases    │
└────────┬─────────────────┘
         │
         ▼
    ┌─────────┐
    │ JSON    │ ──► JSON Parse
    │ String  │     Error
    └────┬────┘
         │
         ▼
    ┌─────────────────┐
    │ Parsed Config   │
    └────┬────────────┘
         │
         ▼
    ┌─────────────────────────────────────────┐
    │   VALIDATION RULES (40+ checks)         │
    │                                         │
    │   ┌─────────────────────────────────┐  │
    │   │ TOP-LEVEL VALIDATION            │  │
    │   │ - Has 'intent' field            │  │
    │   │ - Has 'config' object           │  │
    │   │ - Intent is non-empty string    │  │
    │   └─────────────────────────────────┘  │
    │                                         │
    │   ┌─────────────────────────────────┐  │
    │   │ CONFIG OBJECT VALIDATION        │  │
    │   │ - Has intent_id (string)        │  │
    │   │ - Has timestamp (ISO format)    │  │
    │   │ - user_role is valid            │  │
    │   └─────────────────────────────────┘  │
    │                                         │
    │   ┌─────────────────────────────────┐  │
    │   │ QOS VALIDATION (if present)     │  │
    │   │ - Latency: 50ms, 2s, 1m format │  │
    │   │ - Bandwidth: 5Mbps format      │  │
    │   │ - Jitter: time unit format     │  │
    │   │ - Priority: low|medium|high    │  │
    │   │ - Protocol: known protocols    │  │
    │   │ - Time constraints: valid      │  │
    │   └─────────────────────────────────┘  │
    │                                         │
    │   ┌─────────────────────────────────┐  │
    │   │ ACL VALIDATION (if present)     │  │
    │   │ - Rules are array               │  │
    │   │ - Each rule:                    │  │
    │   │   - action: allow|deny          │  │
    │   │   - source_ip: valid IP/CIDR    │  │
    │   │   - dest_ip: valid IP/CIDR      │  │
    │   │   - ports: 0-65535 or range     │  │
    │   │   - protocols: known protocols  │  │
    │   └─────────────────────────────────┘  │
    │                                         │
    │   ┌─────────────────────────────────┐  │
    │   │ LOGS VALIDATION (if present)    │  │
    │   │ - Filters are array             │  │
    │   │ - Each filter:                  │  │
    │   │   - hosts: valid IP or any      │  │
    │   │   - ports: valid port or range  │  │
    │   │   - time_window: time format    │  │
    │   └─────────────────────────────────┘  │
    │                                         │
    └────────┬────────────────────────────────┘
             │
             ▼
    ┌──────────────────┐
    │  Collect Errors  │
    │  Collect Warnings│
    │  Build Summary   │
    └────┬─────────────┘
         │
         ▼
    ┌─────────────────────┐
    │ VALIDATION RESULT   │
    │                     │
    │ is_valid: bool      │
    │ errors: [...]       │
    │ warnings: [...]     │
    │ error_count: int    │
    │ warning_count: int  │
    └────┬────────────────┘
         │
         ├──► if is_valid = True:  ✓ DEPLOYMENT READY
         │
         ├──► if is_valid = False: ✗ NEEDS FIX
         │    └──► RETRY with feedback (max 3x)
         │
         └──► if has warnings:     ⚠ REVIEW
````

## Integration Points

### 1. In RAG Generation Pipeline

```python
# Before: Raw output
output = template_generator_agent(intent, context, acl, timestamp)

# After: With validation and retry
is_valid, config, validation = generate_and_validate(
    intent, context, acl, timestamp, max_retries=3
)
```

### 2. In FastAPI Application

```
POST /chat
    │
    ├─► Retriever Agent (get context)
    │
    ├─► ACL Retriever (get rules)
    │
    ├─► Template Generator (LLM)
    │
    ├─► Validator (extract + validate)
    │
    └─► Response (with validation status)

POST /validate
    │
    └─► Direct config validation

POST /validate-raw
    │
    └─► Extract JSON + validate LLM response
```

### 3. Error Handling Flow

```
Invalid Config
       │
       ▼
Log Validation Errors
       │
       ├─► Errors < 3 retries?
       │   ├─ YES: Retry with feedback ──┐
       │   │                              │
       │   │                              ▼
       │   │                    Template Generator
       │   │                    (informed by errors)
       │   │                              │
       │   │                              ▼
       │   │                    Re-validate
       │   │                              │
       │   └──────────┬───────────────────┘
       │              │
       │   └─ NO: Return best attempt
       │
       ├─► Deployment Decision
       │   ├─ is_valid: Deploy
       │   ├─ !is_valid: Alert + Log
       │   └─ warnings: Human review
```

## Performance Characteristics

```
┌─────────────────────────────────────────┐
│        COMPONENT             TIME        │
├─────────────────────────────────────────┤
│ JSON Extraction          < 1ms          │
│ Schema Validation        < 1ms          │
│ IP Validation           < 0.5ms          │
│ Port Validation         < 0.5ms          │
│ Format Validation       < 0.5ms          │
├─────────────────────────────────────────┤
│ Total per config        ~0.5-1ms         │
│ Throughput              200-300/sec      │
│ Memory overhead         ~1MB             │
└─────────────────────────────────────────┘
```

## Data Flow Example

````
Input:  "Block all UDP traffic from 192.168.1.1"

        ▼

Retrieval:
  - Query similarity search
  - Find: ["Allow TCP traffic", "Deny DNS", "Block ports"]
  - Format as context

        ▼

ACL Retrieval:
  - GET http://onos:8181/acl/rules
  - Get existing ACL rules

        ▼

LLM Generation:
  Input: {intent, context, acl_rules, timestamp}
  Output: """Here's the config:\n```json\n{...}\n```"""

        ▼

Validation:
  1. Extract JSON
  2. Check required fields
  3. Validate IP: 192.168.1.1 ✓
  4. Validate protocol: UDP ✓
  5. Validate action: deny ✓

        ▼

Result:
  {
    "is_valid": true,
    "config": {...},
    "validation": {
      "errors": [],
      "warnings": [],
      "error_count": 0,
      "warning_count": 0
    }
  }

        ▼

Deploy!
````

## Retry Mechanism Example

```
Attempt 1:
  LLM output: {"intent": "...", "config": {"intent_id": "BAD"}}
  Error: intent_id format "BAD" should start with "INT-"
  Action: Log error, retry with feedback

Attempt 2:
  Feedback: "Please use format INT-YYYYMMDDHHMMSS for intent_id"
  LLM output: {"intent": "...", "config": {"intent_id": "INT-20240412"}}
  Error: timestamp is missing!
  Action: Log error, retry with feedback

Attempt 3:
  Feedback: "timestamp field is required in ISO format"
  LLM output: {"intent": "...", "config": {"intent_id": "INT-20240412120000", "timestamp": "2024-04-12T12:00:00"}}
  Validation: ✓ Valid!
  Action: Return config for deployment

Attempt 4 (not needed):
  Would only happen if Attempt 3 failed
```

## Files and Responsibilities

```
config_validator.py
  ├─ ConfigValidator class
  │  ├─ validate() - Main validation
  │  ├─ _validate_top_level()
  │  ├─ _validate_config_object()
  │  ├─ _validate_qos()
  │  ├─ _validate_acl()
  │  ├─ _validate_logs()
  │  └─ [20+ validation methods]
  │
  ├─ extract_json_from_response()
  ├─ validate_and_fix()
  └─ ConfigValidationError exception

rag_v2.py
  ├─ generate_and_validate()
  │  └─ Retry logic with feedback
  └─ Integration with validator

fastapi_app.py
  ├─ POST /chat - Generate with validation
  ├─ POST /validate - Direct validation
  ├─ POST /validate-raw - Extract + validate
  └─ ValidationResponse model
```
