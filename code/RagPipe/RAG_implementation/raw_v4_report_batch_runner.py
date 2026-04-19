import csv
import subprocess
import sys
from pathlib import Path

N = 10  # Number of runs per query

SCRIPT_DIR = Path(__file__).parent
SCRIPT = SCRIPT_DIR / "raw_v4_report.py"
QUERIES_FILE = SCRIPT_DIR / "queries.txt"


def read_queries(path):
    """Parse a file of comma-separated quoted queries. Multi-line is supported."""
    queries = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f, skipinitialspace=True)
        for row in reader:
            for cell in row:
                cell = cell.strip()
                if cell:
                    queries.append(cell)
    return queries


def main():
    if not QUERIES_FILE.exists():
        print(f"[ERROR] Queries file not found: {QUERIES_FILE}")
        sys.exit(1)

    queries = read_queries(QUERIES_FILE)
    if not queries:
        print(f"[ERROR] No queries parsed from {QUERIES_FILE}")
        sys.exit(1)

    print(f"[INFO] Loaded {len(queries)} queries from {QUERIES_FILE}")
    print(f"[INFO] Running each query {N} times via {SCRIPT.name}")

    for i, query in enumerate(queries, 1):
        print(f"\n{'#' * 80}")
        print(f"# QUERY {i}/{len(queries)}: {query}")
        print(f"{'#' * 80}")
        cmd = [sys.executable, str(SCRIPT), query, "-n", str(N), "--query-index", str(i)]
        result = subprocess.run(cmd)
        if result.returncode != 0:
            print(f"[ERROR] raw_v4_report.py failed for query {i} (exit code {result.returncode})")

    print(f"\n[INFO] Done. Processed {len(queries)} queries, {N} runs each.")


if __name__ == "__main__":
    main()