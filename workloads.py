#!/usr/bin/env python3
"""
Four workloads for the Cache Simulator Lab
1. Matrix Multiplication (ijk / ikj)         - preset sizes 2560 x 2560 and 5120 x 5120
2. Array vs Linked-List Traversal            - preset sizes 10,000 and 50,000
3. Graph Traversal - BFS (Matrix / List)     - preset sizes 10,000 and 50,000 vertices
4. Linear Search vs Binary Search           - preset sizes 10,000 and 50,000 elements

Large inputs are sampled deterministically so traces stay fast and memory-safe:
inner loops always run at full density (preserving real spatial locality) while
outer loops are strided / windowed. Sampling metadata is reported in the UI.
"""

from typing import List, Dict, Optional, Tuple
import math
import random


# ------------------------------------------------------------------
# 1. Matrix Multiplication
# ------------------------------------------------------------------
def generate_matrix_trace(
    N: int,
    order: str = "ijk",
    element_size: int = 8,
    base_A: int = 0x10000000,
    base_B: int = 0x20000000,
    base_C: int = 0x30000000,
    max_inner_iters: int = 30000,
) -> List[int]:
    """Generate memory-access trace for C = A x B (row-major matrices).

    For large N the two outer loops are sampled with a fixed stride s, while the
    innermost loop executes all N iterations. This preserves the exact inner-loop
    stride / spatial locality of ijk vs ikj while keeping the trace tractable.
    """
    trace: List[int] = []
    if N <= 0:
        return trace

    if N ** 3 > max_inner_iters:
        s = int(math.ceil(math.sqrt((N ** 3) / max_inner_iters)))
    else:
        s = 1
    outer = list(range(0, N, s))

    if order == "ijk":
        for i in outer:
            for j in outer:
                c_addr = base_C + (i * N + j) * element_size
                trace.append(c_addr)
                for k in range(N):  # full inner loop (contiguous A row)
                    trace.append(base_A + (i * N + k) * element_size)
                    trace.append(base_B + (k * N + j) * element_size)
                    trace.append(c_addr)
    elif order == "ikj":
        for i in outer:
            for k in outer:
                a_addr = base_A + (i * N + k) * element_size
                for j in range(N):  # full inner loop (contiguous B and C rows)
                    trace.append(a_addr)
                    trace.append(base_B + (k * N + j) * element_size)
                    c_addr = base_C + (i * N + j) * element_size
                    trace.append(c_addr)
                    trace.append(c_addr)
    else:
        raise ValueError("order must be 'ijk' or 'ikj'")
    return trace


# ------------------------------------------------------------------
# 2. Array vs Linked List
# ------------------------------------------------------------------
def generate_array_trace(
    N: int, element_size: int = 8, base: int = 0x10000000
) -> List[int]:
    """Sequential array traversal - excellent spatial locality."""
    return [base + i * element_size for i in range(N)]


def generate_linked_list_trace(
    N: int,
    element_size: int = 16,
    base: int = 0x20000000,
    stride: int = 64,
) -> List[int]:
    """
    Linked-list traversal - nodes at fixed 64-byte stride (one block per node),
    modelling pointer chasing through non-contiguous heap nodes.
    """
    return [base + i * stride for i in range(N)]


# ------------------------------------------------------------------
# 3. Graph Traversal - BFS
# ------------------------------------------------------------------
def generate_bfs_matrix_trace(
    V: int,
    element_size: int = 4,
    base_matrix: int = 0x10000000,
    base_queue: int = 0x30000000,
    base_visited: int = 0x40000000,
    max_matrix_reads: int = 110000,
) -> List[int]:
    """
    BFS on an adjacency-matrix representation: row i is scanned contiguously for
    each dequeued vertex. For very large V a spread of rows (row stride) and a
    contiguous prefix of each row are traced to bound trace size.
    """
    trace: List[int] = []
    if V <= 0:
        return trace
    n_rows = min(V, 32)
    s_u = max(1, V // n_rows)
    prefix = min(V, max(64, max_matrix_reads // n_rows))

    for u in range(0, V, s_u):
        trace.append(base_visited + u * element_size)
        row_base = base_matrix + u * V * element_size
        for v in range(prefix):
            trace.append(row_base + v * element_size)
            if (u + v) % 3 == 0:
                trace.append(base_queue + ((u + v) % V) * element_size)
    return trace


def generate_bfs_list_trace(
    V: int,
    avg_degree: int = 4,
    element_size: int = 8,
    base_nodes: int = 0x10000000,
    base_edges: int = 0x20000000,
    base_queue: int = 0x30000000,
    base_visited: int = 0x40000000,
    max_vertices: int = 12000,
) -> List[int]:
    """
    BFS on an adjacency-list representation. Each vertex walks a small
    contiguous list of neighbors. For large V, vertices are visited with a
    stride across the graph so trace length stays bounded.
    """
    trace: List[int] = []
    if V <= 0:
        return trace
    s_u = max(1, V // min(V, max_vertices))
    for u in range(0, V, s_u):
        trace.append(base_visited + u * element_size)
        trace.append(base_nodes + u * element_size)
        edge_start = base_edges + u * avg_degree * element_size
        for d in range(avg_degree):
            trace.append(edge_start + d * element_size)
            trace.append(base_queue + ((u + d) % V) * element_size)
    return trace


# ------------------------------------------------------------------
# 4. Linear Search vs Binary Search (same sorted array & same keys)
# ------------------------------------------------------------------
def _make_keys(N: int, m: int = 300, seed: int = 12345) -> List[int]:
    rng = random.Random(seed)
    return [rng.randrange(N) for _ in range(m)]


def generate_linear_search_trace(
    N: int,
    key_index: Optional[int] = None,
    element_size: int = 8,
    base: int = 0x10000000,
    max_trace: int = 150000,
) -> List[int]:
    """Linear search repeated over a common key set (capped at max_trace accesses)."""
    trace: List[int] = []
    if N <= 0:
        return trace
    if key_index is not None:
        keys = [max(0, min(key_index, N - 1))]
    else:
        keys = _make_keys(N, 300)
    for key in keys:
        for i in range(key + 1):
            trace.append(base + i * element_size)
        if len(trace) >= max_trace:
            break
    return trace


def generate_binary_search_trace(
    N: int,
    key_index: Optional[int] = None,
    element_size: int = 8,
    base: int = 0x10000000,
    num_queries: int = 300,
) -> List[int]:
    """
    Binary search over the same sorted array and key sequence as linear search.
    """
    trace: List[int] = []
    if N <= 0:
        return trace
    keys = [key_index] if key_index is not None else _make_keys(N, num_queries)
    for key in keys:
        key = max(0, min(key, N - 1))
        lo, hi = 0, N - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            trace.append(base + mid * element_size)
            if mid == key:
                break
            elif mid < key:
                lo = mid + 1
            else:
                hi = mid - 1
    return trace


# ------------------------------------------------------------------
# Helper: write / read traces
# ------------------------------------------------------------------
def write_trace(addresses: List[int], filename: str, fmt: str = "hex") -> None:
    with open(filename, "w") as f:
        for addr in addresses:
            f.write(f"{addr:x}\n" if fmt == "hex" else f"{addr}\n")


def read_trace(filename: str) -> List[int]:
    addrs = []
    with open(filename) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                addrs.append(int(line, 16) if all(c in "0123456789abcdefABCDEF" for c in line) else int(line))
            except ValueError:
                continue
    return addrs


# ------------------------------------------------------------------
# Workload registry (built-in workloads)
# ------------------------------------------------------------------
WORKLOADS = {
    "Matrix Multiplication (ijk)": {
        "generator": lambda n: generate_matrix_trace(n, "ijk"),
        "category": "A",
        "default_sizes": [2560, 5120],
        "size_label": "Matrix size N (N x N)",
        "description": "Classic ijk triple loop - column-wise B access gives poor spatial locality.",
    },
    "Matrix Multiplication (ikj)": {
        "generator": lambda n: generate_matrix_trace(n, "ikj"),
        "category": "A",
        "default_sizes": [2560, 5120],
        "size_label": "Matrix size N (N x N)",
        "description": "ikj loop order - contiguous row accesses on B and C give strong spatial locality.",
    },
    "Array Traversal": {
        "generator": generate_array_trace,
        "category": "B",
        "default_sizes": [10000, 50000],
        "size_label": "Array elements n",
        "description": "Sequential array scan - consecutive elements share cache blocks.",
    },
    "Linked-List Traversal": {
        "generator": generate_linked_list_trace,
        "category": "B",
        "default_sizes": [10000, 50000],
        "size_label": "List nodes n",
        "description": "Pointer chasing through 64-byte strided heap nodes - one node per block.",
    },
    "BFS Adjacency Matrix": {
        "generator": generate_bfs_matrix_trace,
        "category": "B",
        "default_sizes": [10000, 50000],
        "size_label": "Graph vertices V",
        "description": "BFS scanning contiguous rows of the adjacency matrix.",
    },
    "BFS Adjacency List": {
        "generator": generate_bfs_list_trace,
        "category": "B",
        "default_sizes": [10000, 50000],
        "size_label": "Graph vertices V",
        "description": "BFS walking compact neighbor lists - fewer probes per vertex.",
    },
    "Linear Search": {
        "generator": generate_linear_search_trace,
        "category": "B",
        "default_sizes": [10000, 50000],
        "size_label": "Dataset size n",
        "description": "Sequential scans over the array for a shared set of query keys.",
    },
    "Binary Search": {
        "generator": generate_binary_search_trace,
        "category": "B",
        "default_sizes": [10000, 50000],
        "size_label": "Dataset size n",
        "description": "Logarithmic jumping probes on the same array and keys.",
    },
}

# Four built-in workload families (used by the Simulator & Graphs selectors)
WORKLOAD_FAMILIES: Dict[str, dict] = {
    "Matrix Multiplication": {
        "variants": [
            ("ijk loop order", "Matrix Multiplication (ijk)"),
            ("ikj loop order", "Matrix Multiplication (ikj)"),
        ],
        "default_sizes": [2560, 5120],
        "size_label": "Matrix size (N x N)",
        "format_size": lambda n: f"{n} × {n}",
    },
    "Array vs Linked List": {
        "variants": [
            ("Array traversal", "Array Traversal"),
            ("Linked-list traversal", "Linked-List Traversal"),
        ],
        "default_sizes": [10000, 50000],
        "size_label": "Number of elements n",
        "format_size": lambda n: f"n = {n:,}",
    },
    "BFS Graph Traversal": {
        "variants": [
            ("Adjacency matrix", "BFS Adjacency Matrix"),
            ("Adjacency list", "BFS Adjacency List"),
        ],
        "default_sizes": [10000, 50000],
        "size_label": "Graph vertices V",
        "format_size": lambda n: f"V = {n:,}",
    },
    "Linear vs Binary Search": {
        "variants": [
            ("Linear search", "Linear Search"),
            ("Binary search", "Binary Search"),
        ],
        "default_sizes": [10000, 50000],
        "size_label": "Dataset size n",
        "format_size": lambda n: f"n = {n:,}",
    },
}

# Comparison pairs and their full display labels
COMPARISON_PAIRS: List[Tuple[str, str]] = [
    ("Matrix Multiplication (ijk)", "Matrix Multiplication (ikj)"),
    ("BFS Adjacency Matrix", "BFS Adjacency List"),
    ("Array Traversal", "Linked-List Traversal"),
    ("Linear Search", "Binary Search"),
]

COMPARISON_LABELS: List[str] = [
    "Matrix ijk vs Matrix ikj",
    "Adjacency Matrix vs Adjacency List",
    "Array vs Linked List",
    "Linear Search vs Binary Search",
]


def describe_sampling(workload_name: str, n: int, trace_len: int) -> str:
    """Human-readable explanation of how the trace was generated / sampled."""
    w = WORKLOADS[workload_name]
    if "Matrix Multiplication" in workload_name:
        max_inner = 30000
        s = int(math.ceil(math.sqrt((n ** 3) / max_inner))) if n ** 3 > max_inner else 1
        order = "ijk" if "ijk" in workload_name else "ikj"
        full = n * n * (3 * n + 1) if order == "ijk" else n * n * 4 * n
        if s == 1:
            return f"Full exact trace (all N³ inner iterations). Trace length: {trace_len:,}."
        return (
            f"Trace sampled from real loop execution: inner {('k' if order=='ijk' else 'j')}-loop "
            f"runs at full density ({n:,} iterations, full spatial locality preserved); outer two loops "
            f"strided by {s:,} rows. Sampled trace: {trace_len:,} accesses (full unsampled run would be "
            f"≈ {full:,} accesses)."
        )
    if "BFS" in workload_name:
        if "Matrix" in workload_name:
            return (
                f"Contiguous row-prefix scans of 32 vertices spread across V = {n:,} rows. "
                f"Sampled trace: {trace_len:,} accesses (preserves row spatial locality)."
            )
        return (
            f"Adjacency-list walks over {min(n, 12000):,} vertices spread across V = {n:,}. "
            f"Sampled trace: {trace_len:,} accesses."
        )
    if workload_name == "Linear Search":
        return (
            f"Repeated linear scans for a shared set of 300 random keys; trace capped at ~150,000 "
            f"accesses. Sampled trace: {trace_len:,} accesses."
        )
    return f"Full exact trace from program execution. Trace length: {trace_len:,} accesses."


# ------------------------------------------------------------------
# Trace metadata helpers
# ------------------------------------------------------------------
TRACE_BASE_ADDRESSES = {
    "Matrix Multiplication": {"A": hex(0x10000000), "B": hex(0x20000000), "C": hex(0x30000000)},
    "Array Traversal": {"array_base": hex(0x10000000)},
    "Linked-List Traversal": {"node_base": hex(0x20000000), "node_stride_bytes": 64},
    "BFS Adjacency Matrix": {
        "matrix_base": hex(0x10000000),
        "queue_base": hex(0x30000000),
        "visited_base": hex(0x40000000),
    },
    "BFS Adjacency List": {
        "nodes_base": hex(0x10000000),
        "edges_base": hex(0x20000000),
        "queue_base": hex(0x30000000),
        "visited_base": hex(0x40000000),
    },
    "Linear Search": {"data_base": hex(0x10000000), "query_seed": 12345},
    "Binary Search": {"data_base": hex(0x10000000), "query_seed": 12345},
}


def get_trace_metadata(workload_name: str, n: int, trace_len: int, limit: int = 0) -> dict:
    """Structured metadata describing a generated trace and how it was produced."""
    import datetime

    saved_len = min(trace_len, limit) if limit and limit > 0 else trace_len
    if "Matrix Multiplication (ijk)" in workload_name:
        bases = TRACE_BASE_ADDRESSES["Matrix Multiplication"]
        order = "ijk"
    elif "Matrix Multiplication (ikj)" in workload_name:
        bases = TRACE_BASE_ADDRESSES["Matrix Multiplication"]
        order = "ikj"
    else:
        bases = TRACE_BASE_ADDRESSES.get(workload_name, {})
        order = "n/a"

    meta = {
        "workload": workload_name,
        "category": WORKLOADS[workload_name]["category"],
        "input_size_n_or_v": n,
        "input_description": f"N = {n} (N x N matrix)" if "Matrix Multiplication" in workload_name else f"n / V = {n}",
        "loop_order": order,
        "address_format": "hexadecimal byte addresses",
        "base_addresses": bases,
        "element_size_bytes": 8 if ("Matrix" in workload_name or "Array" in workload_name or "Search" in workload_name) else 4,
        "total_generated_accesses": trace_len,
        "saved_accesses_in_file": saved_len,
        "file_truncated_to_limit": bool(limit and 0 < limit < trace_len),
        "sampling_method": describe_sampling(workload_name, n, trace_len),
        "random_replacement_seed": 42,
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    return meta


def write_trace_with_metadata(addresses, filepath: str, metadata: dict, limit: int = 0, fmt: str = "hex") -> None:
    """Write a trace .txt file with '# key: value' metadata headers.

    Lines starting with '#' are ignored by read_trace(), so the file still loads cleanly.
    """
    saved = addresses[:limit] if limit and limit > 0 else addresses
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("# Cache Simulator Lab - Memory Access Trace\n")
        for k, v in metadata.items():
            f.write(f"# {k}: {v}\n")
        f.write("# --- addresses below ---\n")
        for a in saved:
            f.write(f"{a:x}\n" if fmt == "hex" else f"{a}\n")
