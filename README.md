# Configurable Cache Simulator

**Course:** Computer Architecture  
**Project:** Design and Evaluation of a Configurable Cache Simulator

## Features

### Cache Simulator (`cache_simulator.py`)
- **Organizations:** Direct-mapped, Fully Associative, N-way Set-Associative (2/4/8-way)
- **Replacement Policies:** LRU, FIFO, RANDOM (seeded with `42` so results are reproducible)
- Correct tag / index / offset calculation for byte addresses
- Direct-mapped caches automatically ignore the policy selection

### Four Built-in Workloads (`workloads.py`)

| # | Workload | Variants | Preset Input Sizes |
|---|----------|----------|--------------------|
| 1 | Matrix Multiplication | ijk vs ikj | **2560 × 2560** and **5120 × 5120** |
| 2 | Array vs Linked List | Array vs Linked-List traversal | **10,000** and **50,000** |
| 3 | BFS Graph Traversal | Adjacency Matrix vs Adjacency List | **10,000** and **50,000** vertices |
| 4 | Linear vs Binary Search | Linear vs Binary search (same array & keys) | **10,000** and **50,000** |

> **Note on large input traces:** A full unsampled 5120×5120 ijk trace would contain ~536 *billion* addresses and cannot fit in RAM. For large inputs, traces are generated from real loop execution with **full inner-loop density preserved** (so spatial locality of ijk vs ikj is authentic) while outer loops are strided. The Simulator and Graphs tabs display the exact sampling stride and sampled trace length alongside results.

## Interactive UI (4 Tabs) — `app.py`

1. **Simulator**
   - Built-in workloads only.
   - Select one of the 4 workloads, choose the variant (e.g. ijk or ikj), and select **one of the two preset input sizes**.
   - Configure capacity, block size, associativity, and replacement policy, then run a simulation.
   - Traces and simulation results are cached for speed and reproducibility.

2. **Graphs**
   - Select a workload, implementation, and input size.
   - Runs the four parameter experiments (**Associativity, Block Size, Capacity, Replacement Policy**) together.
   - Shows a 2×2 figure **and data tables** for each experiment, with CSV download.

3. **Comparison**
   - Four comparison pairs: Matrix ijk vs ikj, Adjacency Matrix vs Adjacency List, Array vs Linked List, Linear Search vs Binary Search.
   - Select **one shared input size** (presets, or optional custom size).
   - Both variants run on the **exact same input** and the **exact same cache configuration**.
   - Shows a bar chart, a verdict banner, and a side-by-side stats table (accesses, hits, misses, hit rate, miss rate) with CSV download.

4. **Traces**
   - Generate traces from built-in workloads, preview addresses and tag/index/offset fields, download `.txt`, or run a quick cache test.

## Quick Start

```bash
# Install dependencies (Python 3.10+; 3.12 recommended)
pip install -r requirements.txt

# Launch the interactive UI
streamlit run app.py
```

The browser opens at `http://localhost:8501`.

## Project Structure

```
cache_simulator_lab/
├── app.py                  # Streamlit UI (4 tabs)
├── charts.py               # Matplotlib figure builders
├── cache_simulator.py      # Core simulator engine
├── workloads.py            # All four workload generators + sampling metadata
├── README.md
├── traces/
└── results/
```

## Command-Line Interface (`cli.py`) — No Browser Needed

Run these commands from inside the `cache_simulator_lab` folder.

### 1. Run a single simulation

```bash
python cli.py run --workload ijk --size 2560 --capacity 65536 --block 32 --assoc 4 --policy LRU
```

| Flag | Description | Examples |
|------|-------------|----------|
| `--workload` / `-w` | Workload short name | `ijk`, `ikj`, `array`, `list`, `bfs-matrix`, `bfs-list`, `linear`, `binary` |
| `--size` / `-n` | Input size | `2560`, `5120`, `10000`, `50000` |
| `--capacity` / `-c` | Cache capacity in **bytes** | `32768` (32 KB), `65536` (64 KB), `131072` (128 KB), `262144` (256 KB) |
| `--block` / `-b` | Block size in bytes | `16`, `32`, `64`, `128` |
| `--assoc` / `-a` | Associativity | `1` (direct-mapped), `2`, `4`, `8`, or `0` (fully associative) |
| `--policy` / `-p` | Replacement policy | `LRU`, `FIFO`, `RANDOM` |
| `--save` | Also save trace + metadata into `traces/` | flag only |

### 2. Generate trace files with metadata

```bash
python cli.py traces
```

Creates under `traces/`:
- 16 trace `.txt` files (metadata header lines starting with `#`, then hex byte addresses)
- Matching `.json` metadata files
- Master `traces/trace_metadata.csv`

Default: up to 20,000 representative addresses per trace. Use `--limit 0` for the full sampled trace.

### 3. Run all experiments (CSVs + graphs)

```bash
python cli.py experiments
```

Produces:

**Results (`results/`):**
- `experiment_assoc.csv` — hit rate vs associativity  
- `experiment_block.csv` — hit rate vs block size  
- `experiment_cap.csv` — hit rate vs capacity  
- `experiment_pol.csv` — hit rate vs replacement policy  
- `all_experiments_combined.csv` — all sweeps combined  
- `comparison_results.csv` — head-to-head variant comparisons  

**Figures (`assets/`):**
- `experiment_assoc.png`, `experiment_block.png`, `experiment_cap.png`, `experiment_pol.png`, `comparisons.png`

Baseline used by the experiment runner (unless the swept parameter changes):
- Capacity **64 KB**, block **32 B**, associativity **4-way**, policy **LRU**
- RANDOM always uses seed **42** (identical results on every run)

## Reproducing Experiments

1. Install packages: `pip install -r requirements.txt`
2. From `cache_simulator_lab/`, run:
   ```bash
   python cli.py traces
   python cli.py experiments
   ```
   This populates `traces/`, `results/`, and `assets/` with the same data used in the project report.
3. Or use the UI:
   - **Simulator** → Run Simulation  
   - **Graphs** → Run all four experiments (saves figure + CSV + tables)  
   - **Comparison** → Run Comparison  
   - **Traces** → Generate Trace  

Previously the Streamlit UI only simulated in RAM and used browser downloads. The UI and CLI now also write outputs into the project `results/`, `assets/`, and `traces/` folders so experiments can be reproduced offline.
