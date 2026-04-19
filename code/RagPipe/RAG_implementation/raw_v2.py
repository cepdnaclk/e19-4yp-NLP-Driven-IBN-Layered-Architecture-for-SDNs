"""
raw_v2.py

Raw (no-RAG, no-reranker) single-model DeepSeek pipeline. The user intent is
sent directly to the model with the schema prompt template — no retriever,
no FAISS, no re-ranking, no ACL rule fetching, no prior examples.
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_deepseek import ChatDeepSeek

from datetime import datetime
import os
import logging
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# DeepSeek API Key and Endpoint
load_dotenv()
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

if not DEEPSEEK_API_KEY:
    raise EnvironmentError("[ERROR] DEEPSEEK_API_KEY is not set! Please set it in your environment or .env.")


chat_history = [
    SystemMessage(content="You are a helpful network policy expert.")
]


model = ChatDeepSeek(
    model="deepseek-reasoner",
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com",
    temperature=0.1,
)

MAX_HISTORY = 3


def template_generator_agent(user_intent, system_timestamp):
    PROMPT_TEMPLATE = """
    You are a network policy expert.

    The target output must strictly follow **this JSON schema**:

    {{
    "intent": "<Rephrase the user intent in natural language>",
    "config": {{
        "intent_id": "<Generate a unique identifier that includes the current timestamp (e.g., INT-<YYYYMMDDHHMMSS>>",
        "user_role": "<USER_ROLE>", // default: "admin"
        "timestamp": {system_timestamp},
        "QOS": {{
            "application": "<APPLICATION>", // default: "Web Browsing"
            "protocol": "<TRAFFIC_PROTOCOL>", // default=>"http"; "video", "voip", "ftp", "mail", "db", "ssh"
            "latency": "<LATENCY_THRESHOLD>", // e.g., "50ms"
            "bandwidth": "<BANDWIDTH_THRESHOLD>", // e.g., "5Mbps"
            "jitter": "<JITTER_THRESHOLD>", // e.g., "30ms", use milliseconds only
            "priority": "<PRIORITY_LEVEL>" // default: "low"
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
            ]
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

    ---

    **Instructions:**
    - First, provide a brief explanation/reasoning for the intent configuration. **Do not use markdown heading syntax (e.g., '###') for the "Explanation/Reasoning:" and "JSON Configuration:" titles.**
    - Then, provide the JSON configuration wrapped in \\\json and \\\
    - Generate a complete JSON configuration strictly following the schema above.
    - Only fill in sections that are relevant to the given user intent.
    - For irrelevant sections, keep the key but return an empty object {{}} or empty list [].
    - Do not add additional fields that are not specified in the schema when generating the config. Even if a field seems relevant or important, omit it unless it is part of the schema.
    - If a field doesn't apply to the user intent and it doesn't have a default value, don't add that field to the JSON.
    """
    prompt_template = ChatPromptTemplate.from_template(PROMPT_TEMPLATE)
    prompt = prompt_template.format(user_intent=user_intent, system_timestamp=system_timestamp)

    chat_history.append(HumanMessage(content=prompt))

    if len(chat_history) > (MAX_HISTORY * 2 + 1):  # each turn = Human + AI
        chat_history[:] = [chat_history[0]] + chat_history[-(MAX_HISTORY * 2):]

    response_text = model.invoke(chat_history)

    chat_history.append(response_text.content)

    return response_text.content


if __name__ == "__main__":
    user_query = "Block all UDP traffic originating from 192.168.1.1"
    system_timestamp = datetime.now().isoformat()
    output = template_generator_agent(user_query, system_timestamp)
    print("=== AI RESPONSE ===")
    print(output)