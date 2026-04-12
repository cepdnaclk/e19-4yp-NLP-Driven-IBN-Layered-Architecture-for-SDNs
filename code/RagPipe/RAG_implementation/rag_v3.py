import json
import requests
from datetime import datetime
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

# --- Config ---
OPEN_ARENA_URL = "https://aiopenarena.thomsonreuters.com/v3/inference"
OPEN_ARENA_WORKFLOW_ID = "27bb41d4-140b-4f8d-9179-bc57f3efbd62"
OPEN_ARENA_TOKEN = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCIsImtpZCI6IlJERTBPVEF3UVVVMk16Z3hPRUpGTkVSRk5qUkRNakkzUVVFek1qZEZOVEJCUkRVMlJrTTRSZyJ9.eyJodHRwczovL3RyLmNvbS9mZWRlcmF0ZWRfdXNlcl9pZCI6IjYxMzY3ODAiLCJodHRwczovL3RyLmNvbS9mZWRlcmF0ZWRfcHJvdmlkZXJfaWQiOiJUUlNTTyIsImh0dHBzOi8vdHIuY29tL2xpbmtlZF9kYXRhIjpbeyJzdWIiOiJvaWRjfHNzby1hdXRofFRSU1NPfDYxMzY3ODAifV0sImh0dHBzOi8vdHIuY29tL2V1aWQiOiJmZTViMmY2NS1jM2QzLTQ3ZDgtYTM5My02NTBkOTM1NzllZTIiLCJodHRwczovL3RyLmNvbS9hc3NldElEIjoiYTIwODE5OSIsImlzcyI6Imh0dHBzOi8vYXV0aC50aG9tc29ucmV1dGVycy5jb20vIiwic3ViIjoiYXV0aDB8NjhhYmRiZjM4OWJkNzM0NDFkMTUxNjg5IiwiYXVkIjpbIjQ5ZDcwYTU4LTk1MDktNDhhMi1hZTEyLTRmNmUwMGNlYjI3MCIsImh0dHBzOi8vbWFpbi5jaWFtLnRob21zb25yZXV0ZXJzLmNvbS91c2VyaW5mbyJdLCJpYXQiOjE3NzYwMTUwODEsImV4cCI6MTc3NjEwMTQ4MSwic2NvcGUiOiJvcGVuaWQgcHJvZmlsZSBlbWFpbCIsImF6cCI6InRnVVZad1hBcVpXV0J5dXM5UVNQaTF5TnlvTjJsZmxJIn0.nnLqF4Ciyt0MsdvozgA5bpQZ6gm7ZJ_njFf0LFjN8sn9KtRrjuGVi0x_zsiQcbTUn83KwHXOWwFE46ZUOyezFtVE0EkDTTSSgGAb7Z9oPWG6ZhjitXW_mdinZG92vLuorA73YIhXxFFWX7reHYox-Zsp187xU1IHkmJsbhePnmMItzTU7oJTraudGGAWOj55lkb7oK9vUY9BHO9R2gpVSy5JdTbRcZUB6RFs1jLSJj49JyVdGQtkhd4aZ_Tft-vQeu5Ee23aJzGQuiNwnxMMuaDrDVQYQArfOxCPqS5bLlbWNEmoC2J2FOlJ6Huc4iBCtVeImtXt986oy5H191VLig"

# --- Load vector store ---
vector_store_path = "faiss_index_v2"
embedding_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-mpnet-base-v2")

print("[INFO] Loading FAISS index from disk...")
vector_store = FAISS.load_local(vector_store_path, embedding_model, allow_dangerous_deserialization=True)

query = "Block all UDP traffic originating from 192.168.1.1"

print(query)
retrieved_docs = vector_store.similarity_search_with_score(query, k=3)

context = "\n\n".join([
    f"Intent: {doc.page_content}\nConfig: {json.dumps(doc.metadata['config'])}"
    for doc, _ in retrieved_docs
])

system_timestamp = datetime.now().isoformat()

print(context)

PROMPT_TEMPLATE = """
    You are a network policy expert.

    The target output must strictly follow **this JSON schema**:

    {{
    "intent": "<Rephrase the user intent in natural language>",
    "config": {{
        "intent_id": "<Generate a unique identifier that includes the current timestamp (e.g., INT-<YYYYMMDDHHMMSS>>",
        "user_role": "<USER_ROLE>", // default: "admin"
        "timestamp": "{system_timestamp}",
        "QOS": {{
            "application": "<APPLICATION>", // default: "Web Browsing"
            "protocol": "<TRAFFIC_PROTOCOL>", // default=>"http"; "video", "voip", "ftp", "mail", "db", "ssh"
            "latency": "<LATENCY_THRESHOLD>", // e.g., "50ms"
            "bandwidth": "<BANDWIDTH_THRESHOLD>", // e.g., "5Mbps"
            "jitter": "<JITTER_THRESHOLD>", // e.g., "30ms", use milliseconds only
            "priority": "<PRIORITY_LEVEL>", // default: "low"
            "time_constraints": {{
                "start": "<START_TIME>",
                "end": "<END_TIME>",
                "days": ["<DAY_1>", "<DAY_2>"]
        }}
        }},
        "ACL": {{
            "rules": [
                {{
                "action": "<ACTION>", // "allow" or "deny"
                "source_ip": "<SOURCE_IP>", // default: "0.0.0.0/0"
                "destination_ip": "<DESTINATION_IP>", // default: "0.0.0.0/0"
                "source_port": "<SOURCE_PORT>", // default: null
                "destination_port": "<DESTINATION_PORT>", // default: null or array
                "protocols": ["<ALLOW_PROTOCOL_1>", "<ALLOW_PROTOCOL_2>"] // default: ["HTTP"]
                }}
            ],
            "schedule": {{
                "start": "<ACL_START_TIME>",
                "end": "<ACL_END_TIME>"
        }}
        }},
        "LOGS": {{
            "filters": [
                {{
                "hosts": "<HOST_IP>",
                "ports": "<FILTER_PORT>",
                "application": "<FILTER_APPLICATION>",
                "time_window": "<TIME_WINDOW>"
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
    - First, provide a brief explanation/reasoning for the intent configuration. **Do not use markdown heading syntax (e.g., '###') for the "Explanation/Reasoning:" and "JSON Configuration:" titles.**
    - Then, provide the JSON configuration wrapped in \\json and \\
    - Generate a complete JSON configuration strictly following the schema above.
    - Analyze the given relevant examples as an aid to generate the configuration.
    - If the user intent has to create new ACL rules, compare and check whether they conflict with existing rules. If there are conflicts, resolve them by modifying the new rules or suggesting changes to existing rules.
    - Only fill in sections that are relevant to the given user intent.
    - For irrelevant sections, keep the key but return an empty object {{}} or empty list [].
    - Do not add additional fields that are not specified in the schema when generating the config. Even if a field seems relevant or important, omit it unless it is part of the schema.
    - If a field doesn't apply to the user intent and it doesn't have a default value, don't add that field to the JSON.
    """

# Build the prompt with context
prompt = PROMPT_TEMPLATE.format(
    context=context,
    user_intent=query,
    system_timestamp=system_timestamp,
)


def call_open_arena(prompt_text, token):
    payload = json.dumps({
        "workflow_id": OPEN_ARENA_WORKFLOW_ID,
        "query": prompt_text,
        "is_persistence_allowed": True,
        "modelparams": {
            "anthropic_direct.claude-v4.5-sonnet": {
                "budget_tokens": "2048",
                "max_tokens": "64000",
                "enable_websearch": "False",
                "top_k": "250",
                "temperature": "0.1",
                "enable_reasoning": "False",
            }
        },
        "input_variables": {},
        "conversation_id": None,
    })

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"bearer {token}",
    }

    response = requests.post(OPEN_ARENA_URL, headers=headers, data=payload)
    response.raise_for_status()
    return response.json()


# Call OpenArena LLM
print("[INFO] Calling OpenArena...")
result = call_open_arena(prompt, OPEN_ARENA_TOKEN)
print(json.dumps(result, indent=2))
