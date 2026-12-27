#!/usr/bin/env python3
"""Helpers to persist traces, metadata, and result CSVs into project folders."""

import csv
import json
import re
from pathlib import Path

from workloads import get_trace_metadata, write_trace_with_metadata

PROJECT_ROOT = Path(__file__).resolve().parent
TRACES_DIR = PROJECT_ROOT / "traces"
RESULTS_DIR = PROJECT_ROOT / "results"
ASSETS_DIR = PROJECT_ROOT / "assets"


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", text).strip("_")


def save_trace_files(workload_name: str, n: int, addresses, limit: int = 20000, fmt: str = "hex"):
    """
    Save a trace to traces/ as:
      - <workload>_<size>.txt   (with '# metadata:' header lines + addresses)
      - <workload>_<size>.json  (full JSON metadata)
    and update traces/trace_metadata.csv (one row per trace).
    """
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    base = f"{safe_name(workload_name)}_size{n}"
    txt_path = TRACES_DIR / f"{base}.txt"
    json_path = TRACES_DIR / f"{base}.json"

    meta = get_trace_metadata(workload_name, n, len(addresses), limit=limit)
    write_trace_with_metadata(addresses, str(txt_path), meta, limit=limit, fmt=fmt)
    json_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Update master CSV metadata index
    csv_path = TRACES_DIR / "trace_metadata.csv"
    fieldnames = [
        "file", "metadata_json", "workload", "category", "input_size_n_or_v",
        "input_description", "loop_order", "element_size_bytes",
        "total_generated_accesses", "saved_accesses_in_file", "file_truncated_to_limit",
        "base_addresses", "sampling_method", "generated_at",
    ]
    rows = []
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

    row = {
        "file": txt_path.name,
        "metadata_json": json_path.name,
        "workload": meta["workload"],
        "category": meta["category"],
        "input_size_n_or_v": meta["input_size_n_or_v"],
        "input_description": meta["input_description"],
        "loop_order": meta["loop_order"],
        "element_size_bytes": meta["element_size_bytes"],
        "total_generated_accesses": meta["total_generated_accesses"],
        "saved_accesses_in_file": meta["saved_accesses_in_file"],
        "file_truncated_to_limit": meta["file_truncated_to_limit"],
        "base_addresses": json.dumps(meta["base_addresses"]),
        "sampling_method": meta["sampling_method"],
        "generated_at": meta["generated_at"],
    }
    rows = [r for r in rows if r.get("file") != txt_path.name]
    rows.append(row)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    return txt_path, json_path


def append_result_csv(filename: str, rows: list):
    """Append dictionaries to a CSV in results/, creating headers if needed."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / filename
    if not rows:
        return path
    fieldnames = list(rows[0].keys())
    write_header = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            w.writeheader()
        w.writerows(rows)
    return path


def write_result_csv(filename: str, rows: list):
    """Overwrite a CSV in results/ with rows (clean dataset)."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / filename
    if not rows:
        return path
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return path
