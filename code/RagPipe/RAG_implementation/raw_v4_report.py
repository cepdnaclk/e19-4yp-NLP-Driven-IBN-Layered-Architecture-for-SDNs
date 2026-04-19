"""
raw_v4_report.py

Runs the raw (no-RAG, no-reranker) multi-model pipeline from raw_v4, sends the
per-model results to a single-model formatter, and saves a clean markdown
report per run to ./results_raw/.
"""
import argparse
import json
import os
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from raw_v4 import run_multi_model

RESULTS_DIR = Path(__file__).parent / "results_raw"

load_dotenv()
LLM_URL = os.getenv("LLM_URL")
LLM_WORKFLOW_ID_SINGLE = os.getenv("LLM_WORKFLOW_ID_SINGLE")
LLM_TOKEN = os.getenv("LLM_TOKEN")

if not LLM_URL or not LLM_WORKFLOW_ID_SINGLE or not LLM_TOKEN:
    raise EnvironmentError(
        "[ERROR] LLM_URL, LLM_WORKFLOW_ID_SINGLE, and LLM_TOKEN must be set in .env"
    )


def extract_essentials(raw_response):
    """Keep only per-model answers + exec stats and overall totals."""
    result_block = raw_response.get("result", {})
    answers = result_block.get("answer", {})
    cost_track = result_block.get("cost_track", {})
    components = raw_response.get("all_components_log", {})

    per_model = {}
    for model_key, resp_text in answers.items():
        log = components.get(model_key, {})
        per_model[model_key] = {
            "provider": log.get("provider"),
            "model_version": log.get("model_version"),
            "execution_time_sec": log.get("execution_time"),
            "input_tokens": log.get("input_token_count"),
            "output_tokens": log.get("output_token_count"),
            "total_cost_usd": log.get("total_cost"),
            "response": resp_text,
        }

    return {
        "total_cost_usd": cost_track.get("total_cost"),
        "total_input_tokens": cost_track.get("input_token_count"),
        "total_output_tokens": cost_track.get("output_token_count"),
        "total_execution_time_sec": raw_response.get("execution_time"),
        "per_model": per_model,
    }


FORMATTER_PROMPT = """You are a formatting assistant. Below is the output of a multi-model LLM inference run where each model produced a reasoning + JSON network policy config for the same user query.

Produce a clean markdown report with:

1. A header showing the user query, total execution time (seconds), and total cost (USD).
2. A summary table with columns: Model | Provider | Time (s) | Input tokens | Output tokens | Cost (USD). One row per model.
3. A section per model, in this exact layout:
   - An H3 heading with the model key (e.g. `### anthropic_direct.claude-v4-6-sonnet`).
   - The model's reasoning as readable prose (strip any `\\json` or backtick markers from the original text).
   - The JSON config in a fenced ```json code block, pretty-printed with 2-space indent.
4. A short "Notes" section flagging:
   - Any model that returned 0 output tokens (treat as failed).
   - The fastest model and the cheapest model.

Do not add any text outside this report. Do not invent models or fields that aren't in the data.

---

User query: {query}

Run data (JSON):
{data}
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
    """Pull the text answer out of the single-model workflow response."""
    answer = single_llm_response.get("result", {}).get("answer", {})
    if isinstance(answer, dict):
        return "\n\n".join(str(v) for v in answer.values())
    return str(answer)


def generate_report(query):
    """Run one full raw_v4 → formatter pipeline and return the markdown report."""
    print("[INFO] Step 1/3: Running raw (no-RAG) multi-model pipeline via raw_v4...")
    raw = run_multi_model(query)

    print("[INFO] Step 2/3: Extracting essentials...")
    essentials = extract_essentials(raw)
    print(f"[INFO] Got {len(essentials['per_model'])} model responses")

    print("[INFO] Step 3/3: Sending to single-model formatter...")
    format_prompt = FORMATTER_PROMPT.format(
        query=query,
        data=json.dumps(essentials, indent=2, default=str),
    )
    formatted_response = call_single_llm(format_prompt)
    return extract_formatted_text(formatted_response)


def save_report(report, batch_dir, run_index):
    batch_dir.mkdir(parents=True, exist_ok=True)
    filename = batch_dir / f"run{run_index:02d}.md"
    filename.write_text(report)
    return filename


def main():
    parser = argparse.ArgumentParser(description="Run the raw (no-RAG) multi-model formatter report")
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