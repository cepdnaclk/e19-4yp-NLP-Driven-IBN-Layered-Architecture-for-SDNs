"""
rag_v2_report.py

Runs the rag_v2 (DeepSeek) single-model RAG pipeline and saves DeepSeek's raw
response directly as a markdown file.
"""
import argparse
from datetime import datetime
from pathlib import Path

import rag_v2
from rag_v2 import retriever_agent, template_generator_agent

RESULTS_DIR = Path(__file__).parent / "results_deepseek"


def reset_chat_history():
    """Clear rag_v2's accumulating chat_history so each run is independent."""
    if rag_v2.chat_history:
        rag_v2.chat_history[:] = [rag_v2.chat_history[0]]


def generate_report(query):
    """Run one rag_v2 pipeline and return DeepSeek's raw response."""
    print("[INFO] Running rag_v2 pipeline (retriever + DeepSeek)...")
    reset_chat_history()
    context = retriever_agent(query)
    system_timestamp = datetime.now().isoformat()
    return template_generator_agent(query, context, "none", system_timestamp)


def save_report(report, batch_dir, run_index):
    batch_dir.mkdir(parents=True, exist_ok=True)
    filename = batch_dir / f"run{run_index:02d}.md"
    filename.write_text(report)
    return filename


def main():
    parser = argparse.ArgumentParser(description="Run the rag_v2 (DeepSeek) RAG pipeline")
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