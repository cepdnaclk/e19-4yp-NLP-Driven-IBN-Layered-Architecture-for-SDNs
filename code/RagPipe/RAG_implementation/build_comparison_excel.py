"""
build_comparison_excel.py

Walks ./results/<folder>/run*.md (output of rag_v4_report.py), extracts each
model's first JSON block per run, and builds an Excel workbook with one tab
per model. Each tab: rows = unique queries; columns = Query + Run 1 .. Run N.
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

SCRIPT_DIR = Path(__file__).parent
REPORT_TYPE = "comparison"

# Excel cell hard limit
MAX_CELL_CHARS = 32000

QUERY_RE = re.compile(r"\*\*User Query:\*\*\s*(.+)")
JSON_BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
DEEPSEEK_JSON_RE = re.compile(r"\\json\s*\n(.*?)\n\\", re.DOTALL)
DEEPSEEK_JSON_OPEN_RE = re.compile(r"\\json")
JSON_CONFIG_HEADER_RE = re.compile(
    r"(?:\*\*)?JSON Configuration:?(?:\*\*)?",
    re.IGNORECASE,
)


def _extract_balanced_json(text, start):
    """From `start`, find the first '{' and return the matching balanced object."""
    i = text.find("{", start)
    if i < 0:
        return ""
    depth = 0
    for j in range(i, len(text)):
        c = text[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i : j + 1]
    return ""


def load_queries_txt():
    """Read ./queries.txt (comma-separated quoted queries) next to the script."""
    path = SCRIPT_DIR / "queries.txt"
    if not path.exists():
        return []
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f, skipinitialspace=True):
            for cell in row:
                cell = cell.strip()
                if cell:
                    out.append(cell)
    return out


def query_from_folder(folder_name, queries_list):
    """Map folder like 'query3_20260419_005902' → queries_list[2]."""
    m = re.match(r"query(\d+)_", folder_name)
    if m:
        idx = int(m.group(1)) - 1
        if 0 <= idx < len(queries_list):
            return queries_list[idx]
    return f"[Unknown query: {folder_name}]"


def extract_query(text):
    m = QUERY_RE.search(text)
    return m.group(1).strip() if m else None


def parse_models(text):
    """
    Returns {model_key: body}. Tries multi-model (rag_v4) first; falls back to
    single-model (DeepSeek / rag_v2) which becomes one 'deepseek' entry.
    """
    heading_re = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)
    stop_re = re.compile(r"^(?:###\s+|##\s+)", re.MULTILINE)

    models = {}
    for m in heading_re.finditer(text):
        key = m.group(1).strip()
        body_start = m.end()
        stop = stop_re.search(text, pos=body_start)
        body = text[body_start:stop.start()] if stop else text[body_start:]
        if JSON_BLOCK_RE.search(body):
            models[key] = body

    if models:
        return models

    # Fallback: any file with a JSON payload counts as single-model (DeepSeek)
    if (
        JSON_BLOCK_RE.search(text)
        or DEEPSEEK_JSON_RE.search(text)
        or DEEPSEEK_JSON_OPEN_RE.search(text)
        or JSON_CONFIG_HEADER_RE.search(text)
    ):
        return {"deepseek": text}

    return {}


def extract_first_json_block(body):
    """Pull a JSON payload. Handles ```json fences, `\\json ... \\` markers, and
    a `\\json` opener without a closing marker (falls back to balanced braces)."""
    raw = None
    m = JSON_BLOCK_RE.search(body)
    if m:
        raw = m.group(1).strip()
    if raw is None:
        m = DEEPSEEK_JSON_RE.search(body)
        if m:
            raw = m.group(1).strip()
    if raw is None:
        m = DEEPSEEK_JSON_OPEN_RE.search(body)
        if m:
            raw = _extract_balanced_json(body, m.end()).strip()
    if raw is None:
        m = JSON_CONFIG_HEADER_RE.search(body)
        if m:
            raw = _extract_balanced_json(body, m.end()).strip()
    if not raw:
        return ""
    try:
        return json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
    except json.JSONDecodeError:
        return raw


def walk_results(results_dir):
    """Yield (folder, md_path, text) for each run file in the results dir."""
    for folder in sorted(results_dir.iterdir()):
        if not folder.is_dir():
            continue
        for md in sorted(folder.glob("run*.md")):
            yield folder, md, md.read_text()


def derive_output_path(results_dir, report_type):
    """Derive a default xlsx path from the results dir name.
    results/          -> model_<type>.xlsx
    results_raw/      -> model_<type>_raw.xlsx
    results_deepseek/ -> model_<type>_deepseek.xlsx
    """
    name = results_dir.name
    if name == "results":
        suffix = ""
    elif name.startswith("results_"):
        suffix = "_" + name[len("results_"):]
    else:
        suffix = "_" + name
    return SCRIPT_DIR / f"model_{report_type}{suffix}.xlsx"


def build_index(results_dir):
    """
    Build:
      per_query_runs: {query: {run_id: {model_key: body}}}   — canonical ordering
      model_data:    {model_key: {query: {run_id: json_str}}} — cell lookup
    run_id = (folder_name, run_filename_stem)
    """
    queries_list = load_queries_txt()
    per_query_runs = defaultdict(dict)

    for folder, md_path, text in walk_results(results_dir):
        query = extract_query(text)
        if not query:
            query = query_from_folder(folder.name, queries_list)
        models = parse_models(text)
        if not models:
            print(f"[WARN] No model sections in {md_path}")
            continue
        run_id = (folder.name, md_path.stem)
        per_query_runs[query][run_id] = models

    model_data = defaultdict(lambda: defaultdict(dict))
    for query, run_map in per_query_runs.items():
        for run_id, models in run_map.items():
            for key, body in models.items():
                json_str = extract_first_json_block(body)
                # Drop models that never produced any JSON anywhere — handled later
                model_data[key][query][run_id] = json_str

    return per_query_runs, model_data


def safe_sheet_name(name, used):
    """openpyxl enforces <=31 chars and no /\\*?:[]."""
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
    # Canonical run order per query, shared across all model tabs
    query_run_ids = {
        q: sorted(run_map.keys()) for q, run_map in per_query_runs.items()
    }
    max_runs_overall = max((len(ids) for ids in query_run_ids.values()), default=0)

    # Only include models that produced at least one non-empty JSON across all runs
    active_models = {
        key: by_query
        for key, by_query in model_data.items()
        if any(v for runs in by_query.values() for v in runs.values())
    }
    skipped = set(model_data) - set(active_models)
    if skipped:
        print(f"[INFO] Skipping models with no JSON output: {sorted(skipped)}")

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
            ws.column_dimensions[get_column_letter(i)].width = 80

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