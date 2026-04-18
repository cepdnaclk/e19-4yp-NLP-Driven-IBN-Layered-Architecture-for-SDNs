"""
rag_v2_report.py

Runs the rag_v2 (DeepSeek) single-model RAG pipeline, sends the raw reasoning +
JSON response to a formatter LLM, and saves a clean markdown report.
"""
import argparse
import json
import os
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

import rag_v2
from rag_v2 import retriever_agent, template_generator_agent

RESULTS_DIR = Path(__file__).parent / "results_deepseek"

load_dotenv()
LLM_URL = os.getenv("LLM_URL")
LLM_WORKFLOW_ID_SINGLE = os.getenv("LLM_WORKFLOW_ID_SINGLE")
LLM_TOKEN = os.getenv("LLM_TOKEN")

if not LLM_URL or not LLM_WORKFLOW_ID_SINGLE or not LLM_TOKEN:
    raise EnvironmentError(
        "[ERROR] LLM_URL, LLM_WORKFLOW_ID_SINGLE, and LLM_TOKEN must be set in .env"
    )


def reset_chat_history():
    """Clear rag_v2's accumulating chat_history so each run is independent."""
    if rag_v2.chat_history:
        rag_v2.chat_history[:] = [rag_v2.chat_history[0]]


def run_single_model(query):
    """Run rag_v2 pipeline (retriever + DeepSeek template generator) and return raw response."""
    reset_chat_history()
    context = retriever_agent(query)
    system_timestamp = datetime.now().isoformat()
    response = template_generator_agent(query, context, "none", system_timestamp)
    return {
        "query": query,
        "system_timestamp": system_timestamp,
        "model": "deepseek-reasoner",
        "provider": "DeepSeek",
        "response": response,
    }


FORMATTER_PROMPT = """You are a formatting assistant. Below is the output of a single-model LLM inference run where DeepSeek produced a reasoning + JSON network policy config for a user query.

Produce a clean markdown report with:

1. A top-level header showing the user query, model, provider, and timestamp.
2. A section titled `## Reasoning` with the model's reasoning as readable prose. Strip any stray `\\json` or backtick markers from the original text.
3. A section titled `## JSON Configuration` containing the config in a fenced ```json code block, pretty-printed with 2-space indent.

Do not add any text outside this report. Do not invent fields that are not in the raw response.

---

User query: {query}
Model: {model} ({provider})
Timestamp: {timestamp}

Raw model response:
{response}
"""


def call_single_llm(prompt_text):
    payload = json.dumps({
        "workflow_id": LLM_WORKFLOW_ID_SINGLE,
        "query": prompt_text,
        "is_persistence_allowed": False,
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
        "Authorization": f"bearer {LLM_TOKEN}",
    }
    response = requests.post(LLM_URL, headers=headers, data=payload)
    if not response.ok:
        print(f"[ERROR] {response.status_code}: {response.text}")
        response.raise_for_status()
    return response.json()


def extract_formatted_text(single_llm_response):
    answer = single_llm_response.get("result", {}).get("answer", {})
    if isinstance(answer, dict):
        return "\n\n".join(str(v) for v in answer.values())
    return str(answer)


def generate_report(query):
    """Run one full rag_v2 → formatter pipeline and return the markdown report."""
    print("[INFO] Step 1/3: Running rag_v2 pipeline (retriever + DeepSeek)...")
    raw = run_single_model(query)

    print("[INFO] Step 2/3: Building formatter prompt...")
    format_prompt = FORMATTER_PROMPT.format(
        query=raw["query"],
        model=raw["model"],
        provider=raw["provider"],
        timestamp=raw["system_timestamp"],
        response=raw["response"],
    )

    print("[INFO] Step 3/3: Sending to single-model formatter...")
    formatted_response = call_single_llm(format_prompt)
    return extract_formatted_text(formatted_response)


def save_report(report, batch_dir, run_index):
    batch_dir.mkdir(parents=True, exist_ok=True)
    filename = batch_dir / f"run{run_index:02d}.md"
    filename.write_text(report)
    return filename


def main():
    parser = argparse.ArgumentParser(description="Run the rag_v2 (DeepSeek) formatter report")
    parser.add_argument(
        "query",
        type=str,
        help="The user intent / network policy query to run.",
    )
    parser.add_argument(
        "-n", "--runs",
        type=int,
        default=1,
        help="Number of times to run the pipeline. One markdown file per run.",
    )
    parser.add_argument(
        "--query-index",
        type=int,
        default=None,
        help="Optional index of this query in a batch (used in the output folder name).",
    )
    args = parser.parse_args()

    if args.runs < 1:
        parser.error("--runs must be >= 1")

    query = args.query

    batch_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if args.query_index is not None:
        batch_dir = RESULTS_DIR / f"query{args.query_index}_{batch_ts}"
    else:
        batch_dir = RESULTS_DIR / f"batch_{batch_ts}"
    print(f"[INFO] Saving reports under: {batch_dir}")

    for i in range(1, args.runs + 1):
        print(f"\n{'#' * 80}")
        print(f"# RUN {i}/{args.runs}")
        print(f"{'#' * 80}")
        try:
            report = generate_report(query)
            path = save_report(report, batch_dir, i)
            print(f"[INFO] Saved report: {path}")
        except Exception as e:
            print(f"[ERROR] Run {i} failed: {e}")

    print(f"\n[INFO] Done. {args.runs} run(s) complete. Reports in {batch_dir}/")


if __name__ == "__main__":
    main()