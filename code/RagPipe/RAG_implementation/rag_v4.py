import json
import requests
from datetime import datetime
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

# --- Config ---
OPEN_ARENA_URL = "https://aiopenarena.thomsonreuters.com/v3/inference"
OPEN_ARENA_WORKFLOW_ID = "d97d058b-af17-40b5-bafb-f0e0f8f0719b"
OPEN_ARENA_TOKEN = ""

# Models to enable (all others will be disabled)
ENABLED_MODELS = [
    "anthropic_direct.claude-v4-6-sonnet",
    "openai_direct_gpt-5.4",
    "anthropic_direct.claude-v4-5-opus",
    "vertexai_gemini-2.5-pro",
]

ALL_MODELS = {
    "anthropic_direct.claude-v4-6-sonnet": {
        "max_tokens": "64000",
        "enable_websearch": "False",
        "top_k": "250",
        "temperature": "0.1",
        "effort": "high",
        "enable_reasoning": "False",
    },
    "openai_direct_gpt-5.4": {
        "enable_websearch": "False",
        "verbosity": "medium",
        "max_output_tokens": "128000",
        "reasoning": "low",
    },
    "anthropic_direct.claude-v4-5-opus": {
        "budget_tokens": "4096",
        "max_tokens": "64000",
        "enable_websearch": "False",
        "top_k": "250",
        "temperature": "0.1",
        "enable_reasoning": "False",
    },
    "vertexai_gemini-2.5-pro": {
        "temperature": "0.1",
        "top_p": "0.95",
        "max_output_tokens": "8000",
    },
    "openai_direct_gpt-5.2": {
        "enable_websearch": "False",
        "verbosity": "medium",
        "max_output_tokens": "128000",
        "reasoning": "low",
    },
    "openai_direct_gpt-5.1": {
        "enable_websearch": "False",
        "verbosity": "medium",
        "max_output_tokens": "128000",
        "reasoning": "none",
    },
    "anthropic_direct.claude-v4.5-sonnet": {
        "budget_tokens": "2048",
        "max_tokens": "64000",
        "enable_websearch": "False",
        "top_k": "250",
        "temperature": "0.1",
        "enable_reasoning": "False",
    },
    "anthropic_direct.claude-v4.5-haiku": {
        "budget_tokens": "2048",
        "max_tokens": "64000",
        "enable_websearch": "False",
        "top_k": "250",
        "temperature": "0.1",
        "enable_reasoning": "False",
    },
    "anthropic_direct.claude-v4-1-opus": {
        "budget_tokens": "2048",
        "max_tokens": "32000",
        "enable_websearch": "False",
        "top_k": "250",
        "temperature": "0.1",
        "enable_reasoning": "True",
    },
    "vertexai_gemini-2.5-flash": {
        "budget_tokens": "2048",
        "temperature": "0.1",
        "top_p": "0.9",
        "enable_reasoning": "False",
        "max_output_tokens": "8000",
    },
    "openai_o3": {
        "max_completion_tokens": "8192",
    },
    "openai_o4-mini": {
        "max_completion_tokens": "100000",
    },
    "api_trgpt_v3": {
        "temperature": "0.1",
        "top_p": "0.9",
        "max_completion_tokens": "8192",
    },
}

# --- Load vector store ---
vector_store_path = "faiss_index_v2"
embedding_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-mpnet-base-v2")

print("[INFO] Loading FAISS index from disk...")
vector_store = FAISS.load_local(vector_store_path, embedding_model, allow_dangerous_deserialization=True)

query = "Block all UDP traffic originating from 192.168.1.1"

print(f"[QUERY] {query}")
retrieved_docs = vector_store.similarity_search_with_score(query, k=3)

context = "\n\n".join([
    f"Intent: {doc.page_content}\nConfig: {json.dumps(doc.metadata['config'])}"
    for doc, _ in retrieved_docs
])

system_timestamp = datetime.now().isoformat()

print(f"[INFO] Retrieved {len(retrieved_docs)} documents from knowledge base")

PROMPT_TEMPLATE = """
You are a network policy expert.

The target output must strictly follow **this JSON schema**:

{{
  "intent": "<Rephrase the user intent in natural language>",
  "config": {{
    "intent_id": "<Generate a unique INTENT_ID or leave empty>",
    "user_role": "<USER_ROLE>", // default: "admin"
    "timestamp": "<current timestamp in ISO format>",
    "QOS": {{
      "application": "<APPLICATION>", // default: "Web Browsing"
      "category": "<TRAFFIC_CATEGORY>", // default: "web"
      "latency": "<LATENCY_THRESHOLD>", // e.g., "50ms"
      "bandwidth": "<BANDWIDTH_THRESHOLD>", // e.g., "5Mbps"
      "jitter": "<JITTER_THRESHOLD>", // e.g., "30ms"
      "priority": "<PRIORITY_LEVEL>", // default: "low"
      "time_constraints": {{
        "start": "<START_TIME>", // default: now
        "end": "<END_TIME>",     // default: 1 hour later
        "days": ["<DAY_1>", "<DAY_2>"] // default: ["Today"]
      }}
    }},
    "ACL": {{
      "rules": [
        {{
          "action": "<ACTION>", // "allow" or "deny"
          "source_ip": "<SOURCE_IP>", // default: "0.0.0.0/0"
          "destination_ip": "<DESTINATION_IP>", // default: "0.0.0.0/0"
          "source_port": "<SOURCE_PORT>", // default: "any"
          "destination_port": "<DESTINATION_PORT>", // default: "any"
          "protocols": ["<ALLOW_PROTOCOL_1>", "<ALLOW_PROTOCOL_2>"] // default: ["HTTP"]
        }}
      ],
      "schedule": {{
        "start": "<ACL_START_TIME>", // default: now
        "end": "<ACL_END_TIME>"      // default: 24h later
      }}
    }},
    "LOGS": {{
      "filters": [
        {{
          "hosts": "<HOST_IP>", // default: "any"
          "ports": "<FILTER_PORT>", // default: "any"
          "application": "<FILTER_APPLICATION>", // default: "any"
          "time_window": "<TIME_WINDOW>" // default: "5min"
        }}
      ]
    }}
  }}
}}

---

**User Intent:** {user_intent}

**Relevant Examples:**
{context}

---

**Instructions:**
- First, provide a brief explanation/reasoning for the intent configuration
- Then, provide the JSON configuration wrapped in \\json and \\
- Generate a complete JSON configuration strictly following the schema above.
- Only fill in sections that are relevant to the given user intent.
- For the `intent_id` field inside `config`, generate a unique identifier that includes the current timestamp (e.g., INT-<YYYYMMDDHHMMSS>
- For irrelevant sections, keep the key but return an empty object {{}} or empty list [].
"""

# Build the prompt
prompt = PROMPT_TEMPLATE.format(
    context=context,
    user_intent=query,
)


def call_open_arena(prompt_text, token, enabled_models):
    disabled = [m for m in ALL_MODELS if m not in enabled_models]

    payload = json.dumps({
        "workflow_id": OPEN_ARENA_WORKFLOW_ID,
        "query": prompt_text,
        "is_persistence_allowed": False,
        "modelparams": ALL_MODELS,
        "input_variables": {},
        "disabled_components": disabled,
        "conversation_id": None,
    })

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"bearer {token}",
    }

    response = requests.post(OPEN_ARENA_URL, headers=headers, data=payload)
    if not response.ok:
        print(f"[ERROR] {response.status_code}: {response.text}")
        response.raise_for_status()
    return response.json()


def print_results(result):
    if isinstance(result, dict):
        for model_key, model_response in result.items():
            print(f"\n{'='*80}")
            print(f"  MODEL: {model_key}")
            print(f"{'='*80}")
            if isinstance(model_response, dict):
                text = model_response.get("response", model_response.get("text", str(model_response)))
                print(text)
            else:
                print(model_response)
    else:
        print(json.dumps(result, indent=2))


# Call OpenArena with multiple LLMs
print(f"\n[INFO] Calling OpenArena with models: {', '.join(ENABLED_MODELS)}")
result = call_open_arena(prompt, OPEN_ARENA_TOKEN, ENABLED_MODELS)
print_results(result)
