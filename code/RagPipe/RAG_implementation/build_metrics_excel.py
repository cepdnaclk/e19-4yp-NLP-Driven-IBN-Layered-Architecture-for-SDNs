"""
build_metrics_excel.py

Walks ./results/<folder>/run*.md and extracts per-model metrics (execution
time, token counts, cost) from the summary table at the top of each file.
Builds an Excel workbook with one tab per model: rows = queries,
columns = Query + Run 1..N, each cell a formatted metrics string.
"""
import argparse
import re
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

SCRIPT_DIR = Path(__file__).parent
REPORT_TYPE = "metrics"

MAX_CELL_CHARS = 32000

QUERY_RE = re.compile(r"\*\*User Query:\*\*\s*(.+)")
TABLE_RE = re.compile(r"(?:^\|[^\n]+\|\n)+", re.MULTILINE)


def extract_query(text):
    m = QUERY_RE.search(text)
    return m.group(1).strip() if m else None


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_summary_table(text):
    """Return {model_key: {col_name: value, ...}} from the first markdown table."""
    match = TABLE_RE.search(text)
    if not match:
        return {}
    lines = [l for l in match.group().strip().split("\n") if l.strip().startswith("|")]
    if len(lines) < 3:
        return {}

    header = split_row(lines[0])
    metrics = {}
    for row_line in lines[2:]:
        cells = split_row(row_line)
        if len(cells) != len(header):
            continue
        row = dict(zip(header, cells))
        key = row.get("Model") or cells[0]
        if key:
            metrics[key] = row
    return metrics


def format_metrics(row):
    """Render a single row dict as a compact multi-line string for a cell."""
    parts = []
    for k, v in row.items():
        if k == "Model":
            continue
        if v:
            parts.append(f"{k}: {v}")
    return "\n".join(parts)


def walk_results(results_dir):
    for folder in sorted(results_dir.iterdir()):
        if not folder.is_dir():
            continue
        for md in sorted(folder.glob("run*.md")):
            yield folder, md, md.read_text()


def derive_output_path(results_dir, report_type):
    """Derive default xlsx path from results dir name."""
    name = results_dir.name
    if name == "results":
        suffix = ""
    elif name.startswith("results_"):
        suffix = "_" + name[len("results_"):]
    else:
        suffix = "_" + name
    return SCRIPT_DIR / f"model_{report_type}{suffix}.xlsx"


def build_index(results_dir):
    per_query_runs = defaultdict(dict)
    files_scanned = 0
    files_with_metrics = 0

    for folder, md_path, text in walk_results(results_dir):
        files_scanned += 1
        query = extract_query(text)
        if not query:
            # Single-model (DeepSeek) files have no query or metrics — skip silently
            continue
        metrics = parse_summary_table(text)
        if not metrics:
            print(f"[WARN] No summary table in {md_path}")
            continue
        run_id = (folder.name, md_path.stem)
        per_query_runs[query][run_id] = metrics
        files_with_metrics += 1

    if files_scanned and not files_with_metrics:
        print(
            f"[WARN] Scanned {files_scanned} files but none contain a summary metrics table."
        )
        print("[WARN] This is expected for DeepSeek (rag_v2) results, which don't capture metrics.")

    model_data = defaultdict(lambda: defaultdict(dict))
    for query, run_map in per_query_runs.items():
        for run_id, metrics in run_map.items():
            for key, row in metrics.items():
                model_data[key][query][run_id] = format_metrics(row)

    return per_query_runs, model_data


def safe_sheet_name(name, used):
    cleaned = re.sub(r"[\\/*?:\[\]]", "_", name)[:31]
    if cleaned not in used:
        used.add(cleaned)
        return cleaned
    for i in range(2, 100):
        suffix = f"_{i}"
        candidate = cleaned[: 31 - len(suffix)] + suffix
        if candidate not in used:
            used.add(candidate)
            return candidate
    raise ValueError(f"Could not generate unique sheet name for {name}")


def write_excel(per_query_runs, model_data, output_path):
    query_run_ids = {q: sorted(rm.keys()) for q, rm in per_query_runs.items()}
    max_runs_overall = max((len(ids) for ids in query_run_ids.values()), default=0)

    active_models = {
        key: by_query
        for key, by_query in model_data.items()
        if any(v for runs in by_query.values() for v in runs.values())
    }
    skipped = set(model_data) - set(active_models)
    if skipped:
        print(f"[INFO] Skipping models with no metrics: {sorted(skipped)}")

    wb = Workbook()
    wb.remove(wb.active)

    used_names = set()
    for model_key in sorted(active_models):
        ws = wb.create_sheet(title=safe_sheet_name(model_key, used_names))

        header = ["Query"] + [f"Run {i + 1}" for i in range(max_runs_overall)]
        ws.append(header)
        for cell in ws[1]:
            cell.font = Font(bold=True)

        for query in sorted(per_query_runs.keys()):
            row = [query]
            for run_id in query_run_ids[query]:
                val = active_models[model_key].get(query, {}).get(run_id, "")
                if len(val) > MAX_CELL_CHARS:
                    val = val[:MAX_CELL_CHARS] + "\n... [truncated]"
                row.append(val)
            while len(row) < max_runs_overall + 1:
                row.append("")
            ws.append(row)

        ws.column_dimensions["A"].width = 60
        for i in range(2, max_runs_overall + 2):
            ws.column_dimensions[get_column_letter(i)].width = 35

        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")

        ws.freeze_panes = "B2"

    wb.save(output_path)


def main():
    parser = argparse.ArgumentParser(description=f"Build the per-model {REPORT_TYPE} xlsx")
    parser.add_argument(
        "-r", "--results-dir",
        type=Path,
        default=SCRIPT_DIR / "results",
        help="Directory containing query*/run*.md folders (default: ./results)",
    )
    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=None,
        help=f"Output xlsx path (default: auto-derived as model_{REPORT_TYPE}<suffix>.xlsx)",
    )
    args = parser.parse_args()

    results_dir = args.results_dir.resolve()
    output_path = args.output if args.output else derive_output_path(results_dir, REPORT_TYPE)

    if not results_dir.exists():
        print(f"[ERROR] Results dir not found: {results_dir}")
        return

    print(f"[INFO] Scanning {results_dir}")
    per_query_runs, model_data = build_index(results_dir)
    if not per_query_runs:
        print("[ERROR] No data extracted")
        return

    total_runs = sum(len(rm) for rm in per_query_runs.values())
    print(
        f"[INFO] Found {len(per_query_runs)} unique queries, "
        f"{total_runs} total runs, {len(model_data)} distinct models"
    )

    write_excel(per_query_runs, model_data, output_path)
    print(f"[INFO] Saved: {output_path}")


if __name__ == "__main__":
    main()