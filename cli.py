#!/usr/bin/env python3
"""
CLI for the Cache Simulator Lab (no browser needed).

Examples (run from the cache_simulator_lab folder):
  # 1. Run one simulation and print stats
  python cli.py run --workload ijk --size 2560 --capacity 65536 --block 32 --assoc 4 --policy LRU

  # 2. Run one simulation AND save the trace (with metadata) + CSV result into project folders
  python cli.py run --workload ikj --size 5120 --capacity 32768 --block 64 --assoc 8 --policy FIFO --save

  # 3. Generate trace files with metadata for all 8 workload variants (2 input sizes each)
  python cli.py traces

  # 4. Run all experiments (assoc / block / capacity / policy experiments + comparisons)
  #    Saves CSVs to results/ and graphs (PNG) to assets/
  python cli.py experiments
"""

import argparse
import json
import sys
from pathlib import Path

from cache_simulator import CacheSimulator, run_trace
from workloads import (
    WORKLOADS,
    WORKLOAD_FAMILIES,
    COMPARISON_PAIRS,
    COMPARISON_LABELS,
    read_trace,
)
from storage import save_trace_files, append_result_csv, write_result_csv, RESULTS_DIR, ASSETS_DIR

# Short CLI names -> registry keys
WORKLOAD_ALIASES = {
    "ijk": "Matrix Multiplication (ijk)",
    "ikj": "Matrix Multiplication (ikj)",
    "array": "Array Traversal",
    "list": "Linked-List Traversal",
    "bfs-matrix": "BFS Adjacency Matrix",
    "bfs-list": "BFS Adjacency List",
    "linear": "Linear Search",
    "binary": "Binary Search",
}


def resolve_workload(name: str) -> str:
    if name in WORKLOAD_ALIASES:
        return WORKLOAD_ALIASES[name]
    if name in WORKLOADS:
        return name
    raise SystemExit(f"Unknown workload '{name}'. Choose from: {', '.join(WORKLOAD_ALIASES)} or full name.")


def run_one(wl_name: str, size: int, capacity: int, block: int, assoc: int, policy: str) -> dict:
    if assoc == 0:  # fully associative
        assoc = capacity // block
    if (capacity // block) < assoc:
        raise SystemExit("Invalid config: capacity/block_size must be >= associativity.")
    if capacity % block != 0:
        raise SystemExit("Invalid config: capacity must be a multiple of block size.")
    eff_policy = "LRU" if assoc == 1 else policy

    addrs = WORKLOADS[wl_name]["generator"](size)
    cache = CacheSimulator(capacity, block, assoc, eff_policy)
    s = run_trace(cache, addrs)
    return addrs, s


def print_stats(s: dict, wl_name: str, size: int):
    print(f"\nWorkload     : {wl_name} (input size = {size:,})")
    print(f"Configuration: {s['capacity']} B capacity, {s['block_size']} B block, "
          f"{s['associativity']}-way, {s['replacement']}")
    print(f"Sets         : {s['num_sets']:,}  (tag/index/offset bits = {s['tag_bits']}/{s['index_bits']}/{s['offset_bits']})")
    print(f"Accesses     : {s['accesses']:,}")
    print(f"Hits         : {s['hits']:,}")
    print(f"Misses       : {s['misses']:,}")
    print(f"Hit rate     : {s['hit_rate']*100:.2f}%")
    print(f"Miss rate    : {s['miss_rate']*100:.2f}%")


def cmd_run(args):
    wl_name = resolve_workload(args.workload)
    size = int(args.size)
    addrs, s = run_one(wl_name, size, args.capacity, args.block, args.assoc, args.policy)
    print_stats(s, wl_name, size)

    row = {
        "workload": wl_name,
        "size": size,
        "capacity_bytes": args.capacity,
        "block_bytes": args.block,
        "associativity": s["associativity"],
        "policy": s["replacement"],
        "accesses": s["accesses"],
        "hits": s["hits"],
        "misses": s["misses"],
        "hit_rate": s["hit_rate"],
        "miss_rate": s["miss_rate"],
    }
    csv_path = append_result_csv("cli_runs.csv", [row])
    print(f"\nResult appended to: {csv_path}")

    if args.save:
        txt_path, json_path = save_trace_files(wl_name, size, addrs, limit=args.trace_limit)
        print(f"Trace saved to     : {txt_path}")
        print(f"Metadata saved to  : {json_path}")


def cmd_traces(args):
    print("Generating traces with metadata into traces/ ...")
    targets = [resolve_workload(args.workload)] if args.workload else list(WORKLOADS.keys())
    for name in targets:
        for size in WORKLOADS[name]["default_sizes"]:
            addrs = WORKLOADS[name]["generator"](int(size))
            txt_path, json_path = save_trace_files(name, int(size), addrs, limit=args.limit)
            # Verify read_trace skips metadata comment lines correctly
            loaded = read_trace(str(txt_path))
            expected = min(len(addrs), args.limit) if args.limit else len(addrs)
            assert len(loaded) == expected and loaded[0] == addrs[0], "Trace round-trip verification failed!"
            print(f"  {txt_path.name:50s} saved={expected:,} accesses (+ metadata)")
    print("Metadata index written to: traces/trace_metadata.csv")


def cmd_experiments(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    RESULTS_DIR.mkdir(exist_ok=True)
    ASSETS_DIR.mkdir(exist_ok=True)
    targets = list(WORKLOADS.keys()) if args.workload is None else [resolve_workload(args.workload)]
    size_idx = args.preset

    base_cap = 65536  # 64 KB default base for non-swept parameters
    base_blk = 32
    base_assoc = 4
    base_pol = "LRU"

    experiment_rows = []

    # 1-3: numeric experiments across all selected workloads
    plans = [
        ("Associativity", "assoc", [1, 2, 4, 8]),
        ("Block Size", "block", [16, 32, 64, 128]),
        ("Capacity", "cap", [32768, 65536, 131072, 262144]),  # 32, 64, 128, 256 KB
        ("Policy", "pol", ["LRU", "FIFO", "RANDOM"]),
    ]

    for pname, pkey, values in plans:
        print(f"\nRunning {pname} experiment ...")
        pivot = pd.DataFrame(index=[str(v) if pkey != "cap" else f"{v//1024}KB" for v in values])
        for wl_name in targets:
            size = WORKLOADS[wl_name]["default_sizes"][size_idx]
            addrs = WORKLOADS[wl_name]["generator"](size)
            rates = []
            for val in values:
                cap = val if pkey == "cap" else base_cap
                blk = val if pkey == "block" else base_blk
                asc = val if pkey == "assoc" else base_assoc
                pol = val if pkey == "pol" else base_pol
                if asc == 1:
                    pol_eff = "LRU"
                else:
                    pol_eff = pol
                cache = CacheSimulator(cap, blk, asc, pol_eff)
                s = run_trace(cache, addrs)
                rates.append(round(s["hit_rate"] * 100, 2))
                experiment_rows.append({
                    "parameter": pname,
                    "value": val,
                    "workload": wl_name,
                    "input_size": size,
                    "capacity_bytes": cap,
                    "block_bytes": blk,
                    "associativity": asc,
                    "policy": pol_eff,
                    "accesses": s["accesses"],
                    "hits": s["hits"],
                    "misses": s["misses"],
                    "hit_rate": s["hit_rate"],
                    "miss_rate": s["miss_rate"],
                })
            pivot[wl_name] = rates
            print(f"  {wl_name:32s}: {rates}")

        write_result_csv(f"experiment_{pkey}.csv", [r for r in experiment_rows if r["parameter"] == pname])

        # Save a line/bar graph per experiment to assets/
        fig, ax = plt.subplots(figsize=(10, 6))
        for col in pivot.columns:
            if pname == "Policy":
                continue
            ax.plot(pivot.index, pivot[col], marker="o", label=col)
        if pname == "Policy":
            pivot.plot(kind="bar", ax=ax)
        ax.set_xlabel(pname)
        ax.set_ylabel("Hit Rate (%)")
        ax.set_ylim(0, 105)
        ax.set_title(f"Effect of {pname} on Hit Rate")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
        fig.tight_layout()
        out_png = ASSETS_DIR / f"experiment_{pkey}.png"
        fig.savefig(out_png, dpi=150)
        plt.close(fig)
        print(f"  Graph saved to {out_png}")

    write_result_csv("all_experiments_combined.csv", experiment_rows)

    # Comparison pairs: both variants on the SAME input size
    cmp_rows = []
    print("\nRunning comparisons (same input for both variants) ...")
    for idx, (wl_a, wl_b) in enumerate(COMPARISON_PAIRS):
        for size in WORKLOADS[wl_a]["default_sizes"]:
            for name in (wl_a, wl_b):
                addrs = WORKLOADS[name]["generator"](size)
                cache = CacheSimulator(base_cap, base_blk, base_assoc, base_pol)
                s = run_trace(cache, addrs)
                cmp_rows.append({
                    "comparison": COMPARISON_LABELS[idx],
                    "shared_input_size": size,
                    "implementation": name,
                    "capacity_bytes": base_cap,
                    "block_bytes": base_blk,
                    "associativity": base_assoc,
                    "policy": base_pol,
                    "accesses": s["accesses"],
                    "hits": s["hits"],
                    "misses": s["misses"],
                    "hit_rate_pct": round(s["hit_rate"] * 100, 2),
                    "miss_rate_pct": round(s["miss_rate"] * 100, 2),
                })
            print(f"  {COMPARISON_LABELS[idx]} @ {size}: "
                  f"{cmp_rows[-2]['hit_rate_pct']}% vs {cmp_rows[-1]['hit_rate_pct']}%")

    write_result_csv("comparison_results.csv", cmp_rows)

    cmp_df = pd.DataFrame(cmp_rows)
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for ax, (comp_name, sub) in zip(axes.flat, cmp_df.groupby("comparison", sort=False)):
        labels = sub["implementation"].tolist()
        vals = sub["hit_rate_pct"].tolist()
        bars = ax.bar(range(len(labels)), vals, color=["#1f77b4", "#ff7f0e"])
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels([l.split("(")[-1].rstrip(")") if "(" in l else l.split()[0] for l in labels])
        ax.set_ylim(0, 110)
        ax.set_ylabel("Hit Rate (%)")
        ax.set_title(comp_name, fontsize=10)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}", ha="center", fontsize=9)
        ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle(f"Variant Comparisons (shared input; 64KB cache, 32B block, 4-way, LRU)", fontweight="bold")
    fig.tight_layout()
    out_cmp_png = ASSETS_DIR / "comparisons.png"
    fig.savefig(out_cmp_png, dpi=150)
    plt.close(fig)

    print(f"\nAll experiment CSVs saved in : {RESULTS_DIR}")
    print(f"All graphs (PNGs) saved in    : {ASSETS_DIR}")


def build_parser():
    p = argparse.ArgumentParser(description="Cache Simulator Lab CLI")
    sub = p.add_subparsers(dest="command", required=True)

    pr = sub.add_parser("run", help="Run a single simulation from the command line")
    pr.add_argument("--workload", "-w", required=True, help="ijk, ikj, array, list, bfs-matrix, bfs-list, linear, binary (or full name)")
    pr.add_argument("--size", "-n", type=int, required=True, help="Input size N (matrix), n (elements), or V (vertices)")
    pr.add_argument("--capacity", "-c", type=int, default=65536, help="Cache capacity in bytes (e.g. 32768, 65536, 131072, 262144)")
    pr.add_argument("--block", "-b", type=int, default=32, help="Block size in bytes")
    pr.add_argument("--assoc", "-a", type=int, default=4, help="Associativity (1=direct, 0=fully associative, or 2/4/8/16)")
    pr.add_argument("--policy", "-p", default="LRU", choices=["LRU", "FIFO", "RANDOM"], help="Replacement policy")
    pr.add_argument("--save", action="store_true", help="Also save trace + metadata into traces/")
    pr.add_argument("--trace-limit", type=int, default=20000, help="Max addresses saved per trace file (0 = full)")
    pr.set_defaults(func=cmd_run)

    pt = sub.add_parser("traces", help="Generate trace files with metadata for all workloads into traces/")
    pt.add_argument("--workload", "-w", default=None, help="Optional: generate for only one workload")
    pt.add_argument("--limit", type=int, default=20000, help="Max addresses saved per file (0 = full trace)")
    pt.set_defaults(func=cmd_traces)

    pe = sub.add_parser("experiments", help="Run experiments and comparisons; save CSVs to results/ and graphs to assets/")
    pe.add_argument("--workload", "-w", default=None, help="Optional: run experiments for just one workload")
    pe.add_argument("--preset", type=int, default=0, choices=[0, 1], help="Which preset size (0=first, 1=second) for experiments")
    pe.set_defaults(func=cmd_experiments)

    return p


if __name__ == "__main__":
    args = build_parser().parse_args()
    args.func(args)
