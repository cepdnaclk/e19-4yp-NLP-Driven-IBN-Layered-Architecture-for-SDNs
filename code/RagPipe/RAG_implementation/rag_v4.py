import json
import logging
import os
import requests
from datetime import datetime
from dotenv import load_dotenv
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from document_reranker import create_reranker

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Config ---
load_dotenv()
LLM_URL = os.getenv("LLM_URL")
LLM_WORKFLOW_ID = os.getenv("LLM_WORKFLOW_ID_MULTI")
LLM_TOKEN = os.getenv("LLM_TOKEN")

if not LLM_URL or not LLM_WORKFLOW_ID or not LLM_TOKEN:
    raise EnvironmentError(
        "[ERROR] LLM_URL, LLM_WORKFLOW_ID_MULTI, and LLM_TOKEN must be set in .env"
    )

# Initialize re-ranker for document re-ranking
reranker = create_reranker()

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

system_timestamp = datetime.now().isoformat()


def retriever_agent(query, use_reranking: bool = True, rerank_top_k: int = 3, rerank_threshold: float = None):
    """
    Retrieve relevant documents from vector store with optional re-ranking.

    Args:
        query: Search query
        use_reranking: Whether to re-rank retrieved documents
        rerank_top_k: Number of top documents to return after re-ranking
        rerank_threshold: Minimum relevance score threshold (0-1)

    Returns:
        Formatted context string with retrieved documents
    """
    logger.info(f"[INFO] Retrieving documents for query: {query}")

    # Retrieve more documents initially for re-ranking
    k_initial = max(rerank_top_k * 2, 10) if use_reranking else rerank_top_k
    retrieved_docs_with_scores = vector_store.similarity_search_with_score(query, k=k_initial)

    logger.info(f"[INFO] Retrieved {len(retrieved_docs_with_scores)} initial documents")

    # Extract documents (without scores for re-ranker)
    retrieved_docs = [doc for doc, _ in retrieved_docs_with_scores]

    # Re-rank if enabled
    if use_reranking and reranker.is_available():
        logger.info("[INFO] Re-ranking documents using cross-encoder...")
        reranked_docs = reranker.rerank(
            query,
            retrieved_docs,
            top_k=rerank_top_k,
            threshold=rerank_threshold,
        )

        # Log re-ranking scores
        for i, (doc, score) in enumerate(reranked_docs[:3], 1):
            logger.info(f"[INFO] Rank {i}: Score={score:.4f}, Content={doc.page_content[:80]}...")

        retrieved_docs = [doc for doc, _ in reranked_docs]
    else:
        if not use_reranking:
            logger.info("[INFO] Re-ranking disabled")
        else:
            logger.warning("[WARNING] Re-ranker not available, using semantic search order")
        retrieved_docs = retrieved_docs[:rerank_top_k]

    # Format context
    context = "\n\n".join([
        f"Intent: {doc.page_content}\nConfig: {json.dumps(doc.metadata.get('config', {}))}"
        for doc in retrieved_docs
    ])

    logger.info(f"[INFO] Context formatted with {len(retrieved_docs)} documents")
    return context


system_timestamp = datetime.now().isoformat()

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


def call_llm(prompt_text, token, enabled_models):
    disabled = [m for m in ALL_MODELS if m not in enabled_models]

    payload = json.dumps({
        "workflow_id": LLM_WORKFLOW_ID,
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

    response = requests.post(LLM_URL, headers=headers, data=payload)
    if not response.ok:
        print(f"[ERROR] {response.status_code}: {response.text}")
        response.raise_for_status()
    return response.json()


def print_results(result):
    if isinstance(result, dict):
        for model_key, model_response in result.items():
            print(f"\n{'=' * 80}")
            print(f"  MODEL: {model_key}")
            print(f"{'=' * 80}")
            if isinstance(model_response, dict):
                text = model_response.get("response", model_response.get("text", str(model_response)))
                print(text)
            else:
                print(model_response)
    else:
        print(json.dumps(result, indent=2))


def run_multi_model(query):
    """Run the multi-model RAG pipeline for a query and return the raw API response."""
    context = retriever_agent(query)
    print(context)
    prompt = PROMPT_TEMPLATE.format(context=context, user_intent=query, system_timestamp=system_timestamp)
    return call_llm(prompt, LLM_TOKEN, ENABLED_MODELS)


def main():
    query = "Block all UDP traffic originating from 192.168.1.1"
    print(f"[QUERY] {query}")
    print(f"\n[INFO] Calling LLM with models: {', '.join(ENABLED_MODELS)}")
    result = run_multi_model(query)
    print_results(result)


if __name__ == "__main__":
    main()
