#!/usr/bin/env python3
"""
Cache Simulator Lab – Interactive Streamlit UI
Four tabs:
  1. Simulator  (built-in workloads only, 2 preset input sizes selectable)
  2. Graphs     (4 workloads, 4 parameter experiments: assoc / block / capacity / policy)
  3. Comparison (4 comparison pairs, 2 selectable input sizes + optional custom,
                 ONE chart with FOUR lines)
  4. Traces     (built-in workload traces, inspect, download, quick cache test)
"""

import io
import streamlit as st
import pandas as pd

from cache_simulator import CacheSimulator, run_trace
from workloads import (
    WORKLOADS,
    WORKLOAD_FAMILIES,
    COMPARISON_PAIRS,
    COMPARISON_LABELS,
    describe_sampling,
)
from charts import build_single_experiment_figure, build_head_to_head_figure
from storage import save_trace_files, append_result_csv, write_result_csv, safe_name, RESULTS_DIR, ASSETS_DIR

# ------------------------------------------------------------------
# Page config & styling
# ------------------------------------------------------------------
st.set_page_config(
    page_title="Cache Simulator Lab",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .main-header { font-size: 2.2rem; font-weight: 700; color: #1f77b4; margin-bottom: 0.2rem; }
    .sub-header { font-size: 1.05rem; color: #555; margin-bottom: 1.2rem; }
    .stTabs [data-baseweb="tab"] { padding: 10px 20px; border-radius: 6px 6px 0 0; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------
# Cached trace & simulation helpers (reproducible + avoids duplicate work)
# ------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def get_trace(wl_name: str, size: int):
    return WORKLOADS[wl_name]["generator"](int(size))


@st.cache_data(show_spinner=False)
def run_sim_cached(wl_name: str, size: int, capacity: int, block: int, assoc: int, policy: str):
    addrs = get_trace(wl_name, size)
    cache = CacheSimulator(capacity, block, assoc, policy)
    return run_trace(cache, addrs)


def effective_assoc(assoc_choice, capacity: int, block: int) -> int:
    # assoc_choice == 0 means Fully associative
    if assoc_choice == 0:
        return capacity // block
    return int(assoc_choice)


ASSOC_OPTIONS = [1, 2, 4, 8, 16, 0]
def assoc_label(x):
    if x == 1:
        return "Direct-mapped"
    if x == 0:
        return "Fully associative"
    return f"{x}-way set associative"


# ------------------------------------------------------------------
# Sidebar
# ------------------------------------------------------------------
st.sidebar.title("⚙️ About")
st.sidebar.markdown(
    "Built-in cache simulator with **4 workloads** and **4 tabs**.\n\n"
    "- Traces come from real loop/algorithm address arithmetic.\n"
    "- Traces and simulation results are cached and reproducible.\n"
    "- RANDOM replacement uses a fixed seed (42)."
)

# ------------------------------------------------------------------
# Header & Tabs
# ------------------------------------------------------------------
st.markdown('<p class="main-header">🧠 Configurable Cache Simulator Lab</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="sub-header">Design & Evaluation of a Cache Simulator</p>',
    unsafe_allow_html=True,
)

tab1, tab2, tab3, tab4 = st.tabs(
    ["🖥️ Simulator", "📊 Graphs", "⚖️ Comparison", "📜 Traces"]
)


# ==================================================================
# TAB 1 – Simulator (built-in workloads, preset sizes, manual Run button)
# ==================================================================
with tab1:
    st.header("Interactive Cache Simulator")

    col_cfg, col_wl = st.columns([1, 1])

    with col_cfg:
        st.subheader("Cache Configuration")
        capacity = st.selectbox(
            "Cache Capacity",
            options=[32768, 65536, 131072, 262144],
            index=0,
            format_func=lambda x: f"{x//1024} KB",
            key="sim_cap",
        )
        block_size = st.selectbox(
            "Block Size",
            options=[16, 32, 64, 128],
            index=1,
            format_func=lambda x: f"{x} B",
            key="sim_blk",
        )
        assoc_choice = st.selectbox(
            "Associativity",
            options=ASSOC_OPTIONS,
            index=2,
            format_func=assoc_label,
            key="sim_assoc",
        )
        assoc = effective_assoc(assoc_choice, capacity, block_size)
        policy = st.selectbox(
            "Replacement Policy",
            options=["LRU", "FIFO", "RANDOM"],
            index=0,
            disabled=(assoc == 1),
            help="Direct-mapped caches do not use a replacement policy." if assoc == 1 else None,
            key="sim_pol",
        )

        eff_pol = policy if assoc > 1 else "LRU"
        geom_num_sets = (capacity // block_size) // assoc
        st.caption(f"{capacity//block_size:,} blocks · {geom_num_sets:,} sets · {assoc}-way")

    with col_wl:
        st.subheader("Built-in Workload")
        fam_name = st.selectbox(
            "Select workload",
            options=list(WORKLOAD_FAMILIES.keys()),
            key="sim_fam",
        )
        fam = WORKLOAD_FAMILIES[fam_name]
        variant_labels = [v[0] for v in fam["variants"]]
        variant_choice = st.selectbox(
            "Implementation / variant",
            options=variant_labels,
            key=f"sim_var_{fam_name}",
        )
        wl_name = dict(fam["variants"])[variant_choice]

        size_options = fam["default_sizes"]
        size = st.selectbox(
            "Input size",
            options=size_options,
            index=0,
            format_func=fam["format_size"],
            key=f"sim_size_{fam_name}_{wl_name}",
        )

    current_cfg_key = (wl_name, int(size), capacity, block_size, assoc, eff_pol)

    if st.button("▶️ Run Simulation", type="primary", key="run_sim_btn", width="stretch"):
        with st.spinner("Simulating…"):
            addrs = get_trace(wl_name, int(size))
            stats = run_sim_cached(wl_name, int(size), capacity, block_size, assoc, eff_pol)
        st.session_state["sim_run"] = {
            "cfg_key": current_cfg_key,
            "stats": stats,
            "trace_len": len(addrs),
            "wl_name": wl_name,
            "size": int(size),
            "size_label": fam["format_size"](int(size)),
            "capacity": capacity,
            "block_size": block_size,
            "assoc": assoc,
            "policy": eff_pol,
            "locality": WORKLOADS[wl_name]["description"],
        }
        append_result_csv("ui_simulator_runs.csv", [{
            "workload": wl_name,
            "size": int(size),
            "capacity_bytes": capacity,
            "block_bytes": block_size,
            "associativity": assoc,
            "policy": eff_pol,
            "accesses": stats["accesses"],
            "hits": stats["hits"],
            "misses": stats["misses"],
            "hit_rate": stats["hit_rate"],
            "miss_rate": stats["miss_rate"],
        }])

    if "sim_run" not in st.session_state:
        st.info("Select your settings above and click **Run Simulation** to see the results.")
    else:
        run = st.session_state["sim_run"]
        if run["cfg_key"] != current_cfg_key:
            st.warning("Settings changed — click **Run Simulation** to run with the new settings.")

        stats = run["stats"]
        st.success(f"Simulation finished – **{stats['accesses']:,}** memory accesses processed.")

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Total Accesses", f"{stats['accesses']:,}")
        m2.metric("Cache Hits", f"{stats['hits']:,}")
        m3.metric("Cache Misses", f"{stats['misses']:,}")
        m4.metric("Hit Rate", f"{stats['hit_rate']*100:.2f}%")
        m5.metric("Miss Rate", f"{stats['miss_rate']*100:.2f}%")

        st.progress(min(1.0, max(0.0, stats["hit_rate"])), text=f"Hit rate: {stats['hit_rate']*100:.2f}%")

        with st.expander("Cache geometry & address-bit breakdown"):
            c1, c2 = st.columns(2)
            with c1:
                st.write(f"**Offset bits:** {stats['offset_bits']}")
                st.write(f"**Index bits:** {stats['index_bits']}")
                st.write(f"**Tag bits:** {stats['tag_bits']}")
                st.write(f"**Number of sets:** {stats['num_sets']:,}")
            with c2:
                st.write(f"**Workload:** {run['wl_name']} ({run['size_label']})")
                st.write(f"**Total capacity:** {run['capacity']//1024} KB")
                st.write(f"**Block size:** {run['block_size']} B")
                st.write(f"**Replacement:** {'Fixed by mapping (DM)' if run['assoc'] == 1 else run['policy']}")


# ==================================================================
# TAB 2 – Graphs (4 workloads; 4 graphs each paired with its own table)
# ==================================================================
with tab2:
    st.header("Parameter Experiment Graphs & Tables")
    st.markdown(
        "Pick one of the **4 workloads**, an implementation and one of its **two input sizes**, "
        "then run to get **4 graphs with 4 matching tables** — each data point appears only once."
    )

    g1, g2, g3, g4 = st.columns(4)
    with g1:
        graph_fam = st.selectbox(
            "Workload (4 built-in workloads)",
            options=list(WORKLOAD_FAMILIES.keys()),
            key="graph_fam",
        )
        gfam = WORKLOAD_FAMILIES[graph_fam]
    with g2:
        graph_variant = st.selectbox(
            "Implementation",
            options=[v[0] for v in gfam["variants"]],
            key=f"graph_var_{graph_fam}",
        )
        graph_wl = dict(gfam["variants"])[graph_variant]
    with g3:
        graph_size = st.selectbox(
            "Input size",
            options=gfam["default_sizes"],
            index=0,
            format_func=gfam["format_size"],
            key=f"graph_size_{graph_fam}",
        )
    with g4:
        base_policy = st.selectbox(
            "Base policy",
            options=["LRU", "FIFO", "RANDOM"],
            index=0,
            key="graph_pol",
        )

    if st.button("▶️ Run all four experiments", type="primary", key="run_graphs"):
        with st.spinner("Generating trace and running 15 cache simulations…"):
            addrs = get_trace(graph_wl, int(graph_size))
            trace_len = len(addrs)
            base_cap = 32768   # 32 KB base capacity
            base_blk = 32      # 32 B base block size
            base_assoc = 4     # 4-way base associativity
            size_int = int(graph_size)

            def make_row(s):
                return {
                    "Accesses": s["accesses"],
                    "Hits": s["hits"],
                    "Misses": s["misses"],
                    "Hit Rate (%)": round(s["hit_rate"] * 100, 2),
                    "Miss Rate (%)": round(s["miss_rate"] * 100, 2),
                }

            # 1. Associativity experiment
            assoc_rows = []
            for a, label in [(1, "Direct (DM)"), (2, "2-way"), (4, "4-way"), (8, "8-way")]:
                pol = "LRU" if a == 1 else base_policy
                s = run_sim_cached(graph_wl, size_int, base_cap, base_blk, a, pol)
                assoc_rows.append({"Associativity": label, **make_row(s)})
            assoc_df = pd.DataFrame(assoc_rows).drop_duplicates(subset=["Associativity"]).reset_index(drop=True)

            # 2. Block size experiment
            blk_rows = []
            for b in [16, 32, 64, 128]:
                s = run_sim_cached(graph_wl, size_int, base_cap, b, base_assoc, base_policy)
                blk_rows.append({"Block Size (bytes)": b, **make_row(s)})
            block_df = pd.DataFrame(blk_rows).drop_duplicates(subset=["Block Size (bytes)"]).reset_index(drop=True)

            # 3. Capacity experiment (32 / 64 / 128 / 256 KB)
            cap_rows = []
            for cap in [32768, 65536, 131072, 262144]:
                s = run_sim_cached(graph_wl, size_int, cap, base_blk, base_assoc, base_policy)
                cap_rows.append({"Capacity (KB)": cap // 1024, **make_row(s)})
            cap_df = pd.DataFrame(cap_rows).drop_duplicates(subset=["Capacity (KB)"]).reset_index(drop=True)

            # 4. Policy experiment
            pol_rows = []
            for p in ["LRU", "FIFO", "RANDOM"]:
                s = run_sim_cached(graph_wl, size_int, base_cap, base_blk, base_assoc, p)
                pol_rows.append({"Policy": p, **make_row(s)})
            pol_df = pd.DataFrame(pol_rows).drop_duplicates(subset=["Policy"]).reset_index(drop=True)

            # Build the 4 separate figures
            figs = {
                "assoc": build_single_experiment_figure(
                    "1. Effect of Associativity", "Associativity",
                    assoc_df["Associativity"].tolist(), assoc_df["Hit Rate (%)"].tolist(), kind="bar",
                ),
                "block": build_single_experiment_figure(
                    "2. Effect of Block Size", "Block Size (bytes)",
                    [f"{b} B" for b in block_df["Block Size (bytes)"]], block_df["Hit Rate (%)"].tolist(), kind="line",
                ),
                "cap": build_single_experiment_figure(
                    "3. Effect of Cache Capacity", "Cache Capacity (KB)",
                    [f"{c} KB" for c in cap_df["Capacity (KB)"]], cap_df["Hit Rate (%)"].tolist(), kind="line",
                ),
                "pol": build_single_experiment_figure(
                    "4. Effect of Replacement Policy", "Replacement Policy",
                    pol_df["Policy"].tolist(), pol_df["Hit Rate (%)"].tolist(), kind="bar",
                ),
            }

            # Save each CSV and PNG once (overwrite cleanly -> no accumulated duplicates)
            RESULTS_DIR.mkdir(exist_ok=True)
            ASSETS_DIR.mkdir(exist_ok=True)
            for key, d in [("assoc", assoc_df), ("block", block_df), ("cap", cap_df), ("pol", pol_df)]:
                d.to_csv(RESULTS_DIR / f"ui_experiment_{key}.csv", index=False)
                figs[key].savefig(ASSETS_DIR / f"ui_experiment_{key}.png", dpi=150, bbox_inches="tight")

            # Combined download file (each row tagged with its experiment, no duplicate rows)
            combined_rows = []
            for exp_name, d, col in [
                ("Associativity", assoc_df, "Associativity"),
                ("Block Size", block_df, "Block Size (bytes)"),
                ("Capacity", cap_df, "Capacity (KB)"),
                ("Policy", pol_df, "Policy"),
            ]:
                for rec in d.to_dict("records"):
                    combined_rows.append({"Experiment": exp_name, "Setting": rec[col], **{k: v for k, v in rec.items() if k != col}})
            combined_df = pd.DataFrame(combined_rows).drop_duplicates(subset=["Experiment", "Setting"]).reset_index(drop=True)

            # Overwrite session_state (never append -> re-running never duplicates tables)
            st.session_state["graph_data"] = {
                "label": f"{graph_wl} ({gfam['format_size'](size_int)})",
                "workload": graph_wl,
                "trace_len": trace_len,
                "assoc_df": assoc_df,
                "block_df": block_df,
                "cap_df": cap_df,
                "pol_df": pol_df,
                "combined_csv": combined_df.to_csv(index=False),
            }

    if "graph_data" in st.session_state:
        gd = st.session_state["graph_data"]
        st.subheader(f"Results for: {gd['label']}")
        st.caption(f"Trace length: {gd['trace_len']:,} accesses. Each table below matches the graph directly above it — no rows are repeated between tables.")

        row1_left, row1_right = st.columns(2)
        with row1_left:
            st.markdown("#### 1. Associativity (Graph + Table)")
            fig1 = build_single_experiment_figure(
                "Effect of Associativity", "Associativity",
                gd["assoc_df"]["Associativity"].tolist(), gd["assoc_df"]["Hit Rate (%)"].tolist(), kind="bar",
            )
            st.pyplot(fig1)
            st.dataframe(gd["assoc_df"], hide_index=True, width="stretch")

        with row1_right:
            st.markdown("#### 2. Block Size (Graph + Table)")
            fig2 = build_single_experiment_figure(
                "Effect of Block Size", "Block Size (bytes)",
                [f"{b} B" for b in gd["block_df"]["Block Size (bytes)"]], gd["block_df"]["Hit Rate (%)"].tolist(), kind="line",
            )
            st.pyplot(fig2)
            st.dataframe(gd["block_df"], hide_index=True, width="stretch")

        row2_left, row2_right = st.columns(2)
        with row2_left:
            st.markdown("#### 3. Cache Capacity (Graph + Table)")
            fig3 = build_single_experiment_figure(
                "Effect of Cache Capacity", "Cache Capacity (KB)",
                [f"{c} KB" for c in gd["cap_df"]["Capacity (KB)"]], gd["cap_df"]["Hit Rate (%)"].tolist(), kind="line",
            )
            st.pyplot(fig3)
            st.dataframe(gd["cap_df"], hide_index=True, width="stretch")

        with row2_right:
            st.markdown("#### 4. Replacement Policy (Graph + Table)")
            fig4 = build_single_experiment_figure(
                "Effect of Replacement Policy", "Replacement Policy",
                gd["pol_df"]["Policy"].tolist(), gd["pol_df"]["Hit Rate (%)"].tolist(), kind="bar",
            )
            st.pyplot(fig4)
            st.dataframe(gd["pol_df"], hide_index=True, width="stretch")

        st.download_button(
            "⬇️ Download all results as one CSV",
            gd["combined_csv"],
            file_name=f"experiment_{safe_name(gd['workload'])}_all.csv",
            mime="text/csv",
        )


# ==================================================================
# TAB 3 – Comparison (two variants on the SAME input size)
# ==================================================================
with tab3:
    st.header("Workload Pair Comparison — Same Input, Two Variants")

    pair_idx = st.selectbox(
        "Select comparison",
        options=list(range(len(COMPARISON_PAIRS))),
        format_func=lambda i: COMPARISON_LABELS[i],
        key="cmp_pair_idx",
    )
    wl_a, wl_b = COMPARISON_PAIRS[pair_idx]
    presets = WORKLOADS[wl_a]["default_sizes"]

    def fmt_input_label(n):
        if "BFS" in wl_a:
            return f"V = {n:,} vertices"
        if "Matrix Multiplication" in wl_a:
            return f"{n:,} × {n:,} matrix (N = {n:,})"
        return f"n = {n:,} elements"

    st.markdown(f"**Variant A:** {wl_a}  \n**Variant B:** {wl_b}")

    # ---- ONE shared input size (presets + optional Custom) ----
    CUSTOM_SENTINEL = -1
    input_options = list(presets) + [CUSTOM_SENTINEL]
    sel_col, cfg_col = st.columns([1, 2])
    with sel_col:
        st.subheader("Shared Input Size")
        s_sel = st.radio(
            "Input used for BOTH variants",
            options=input_options,
            index=0,
            format_func=lambda v: "Custom input…" if v == CUSTOM_SENTINEL else fmt_input_label(v),
            key=f"cmp_shared_input_{pair_idx}",
        )
        if s_sel == CUSTOM_SENTINEL:
            shared_size = int(
                st.number_input(
                    "Custom input size (used for both)",
                    min_value=8,
                    max_value=1_000_000,
                    value=presets[0],
                    step=8,
                    key=f"cmp_custom_shared_{pair_idx}",
                )
            )
        else:
            shared_size = int(s_sel)

    with cfg_col:
        st.subheader("Cache Configuration (identical for both)")
        cc1, cc2 = st.columns(2)
        with cc1:
            cmp_cap = st.selectbox(
                "Capacity",
                [32768, 65536, 131072, 262144],
                index=0,
                format_func=lambda x: f"{x//1024} KB",
                key=f"cmp_cap_{pair_idx}",
            )
            cmp_assoc_choice = st.selectbox(
                "Associativity",
                [1, 2, 4, 8, 0],
                index=2,
                format_func=assoc_label,
                key=f"cmp_assoc_{pair_idx}",
            )
        with cc2:
            cmp_blk = st.selectbox("Block size", [16, 32, 64, 128], index=1, format_func=lambda x: f"{x} B", key=f"cmp_blk_{pair_idx}")
            cmp_pol = st.selectbox("Replacement policy", ["LRU", "FIFO", "RANDOM"], key=f"cmp_pol_{pair_idx}")
        cmp_assoc = effective_assoc(cmp_assoc_choice, cmp_cap, cmp_blk)
        eff_cmp_pol = cmp_pol if cmp_assoc > 1 else "LRU"
        st.caption(
            f"Cache used: {cmp_cap//1024} KB, {cmp_blk}B block, "
            f"{cmp_assoc if cmp_assoc_choice != 0 else f'{cmp_assoc} (fully associative)'} ways, "
            f"{'Fixed mapping (DM)' if cmp_assoc == 1 else eff_cmp_pol}"
        )

        if st.button("▶️ Run Comparison", type="primary", key="run_cmp_head2head"):
            with st.spinner(f"Simulating both variants on the same input ({shared_size:,})…"):
                stats_a = run_sim_cached(wl_a, shared_size, cmp_cap, cmp_blk, cmp_assoc, eff_cmp_pol)
                stats_b = run_sim_cached(wl_b, shared_size, cmp_cap, cmp_blk, cmp_assoc, eff_cmp_pol)
            rows = []
            for name, s in [(wl_a, stats_a), (wl_b, stats_b)]:
                rows.append(
                    {
                        "Implementation": name,
                        "Shared Input": fmt_input_label(shared_size),
                        "Accesses": s["accesses"],
                        "Hits": s["hits"],
                        "Misses": s["misses"],
                        "Hit Rate (%)": round(s["hit_rate"] * 100, 2),
                        "Miss Rate (%)": round(s["miss_rate"] * 100, 2),
                    }
                )
            append_result_csv("ui_comparison_results.csv", rows)
            st.session_state["cmp_h2h"] = {
                "df": pd.DataFrame(rows),
                "wl_a": wl_a,
                "wl_b": wl_b,
                "size": shared_size,
                "input_label": fmt_input_label(shared_size),
                "label": COMPARISON_LABELS[pair_idx],
            }

    if "cmp_h2h" in st.session_state:
        res = st.session_state["cmp_h2h"]
        df = res["df"]
        st.markdown("---")
        st.subheader(f"Comparison Result: {res['wl_a']}  vs  {res['wl_b']}")

        hit_a = df.iloc[0]["Hit Rate (%)"]
        hit_b = df.iloc[1]["Hit Rate (%)"]
        miss_a = df.iloc[0]["Misses"]
        miss_b = df.iloc[1]["Misses"]
        diff = abs(hit_a - hit_b)
        if diff < 0.005:
            st.info("Both variants achieve essentially the same hit rate on this input and cache.")
        else:
            winner = res["wl_a"] if hit_a > hit_b else res["wl_b"]
            loser = res["wl_b"] if hit_a > hit_b else res["wl_a"]
            st.success(f"🏆 **{winner}** achieves a **{diff:.2f} percentage point** higher hit rate than **{loser}** on the same input.")
        st.caption(f"Cache misses: {res['wl_a']} = {miss_a:,} misses vs {res['wl_b']} = {miss_b:,} misses (compare access counts as well).")

        fig = build_head_to_head_figure(res["wl_a"], res["wl_b"], hit_a, hit_b, res["input_label"])
        st.pyplot(fig)
        st.dataframe(df, width="stretch")

        csv_buf = io.StringIO()
        df.to_csv(csv_buf, index=False)
        st.download_button(
            "⬇️ Download comparison CSV",
            csv_buf.getvalue(),
            file_name="comparison_same_input_results.csv",
            mime="text/csv",
        )


# ==================================================================
# TAB 4 – Traces
# ==================================================================
with tab4:
    st.header("Memory-Access Trace Generator & Viewer")
    st.markdown("Generate traces from any of the four built-in workloads, inspect them and download them.")

    tcol1, tcol2 = st.columns(2)
    with tcol1:
        st.subheader("Trace parameters")
        t_fam = st.selectbox("Workload", options=list(WORKLOAD_FAMILIES.keys()), key="trace_fam")
        tfam = WORKLOAD_FAMILIES[t_fam]
        t_var_label = st.selectbox("Implementation", options=[v[0] for v in tfam["variants"]], key=f"trace_var_{t_fam}")
        t_wl = dict(tfam["variants"])[t_var_label]
        t_size = st.selectbox("Input size", options=tfam["default_sizes"], format_func=tfam["format_size"], key=f"trace_size_{t_fam}")
        fmt = st.radio("Address format", ["hex", "decimal"], horizontal=True, key="trace_fmt")

        if st.button("Generate Trace", type="primary", key="gen_trace"):
            with st.spinner("Generating…"):
                addrs = get_trace(t_wl, int(t_size))
                st.session_state["trace_addrs"] = addrs
                st.session_state["trace_meta"] = {
                    "workload": t_wl,
                    "size": int(t_size),
                    "length": len(addrs),
                    "fmt": fmt,
                }
                txt_p, json_p = save_trace_files(t_wl, int(t_size), addrs, limit=20000, fmt=fmt)
                st.session_state["trace_saved_files"] = (txt_p.name, json_p.name)

    with tcol2:
        st.subheader("Upload an existing trace (.txt)")
        up = st.file_uploader("Trace file (.txt)", type=["txt"], key="trace_up")
        if up is not None and st.button("Load uploaded trace", key="load_up"):
            addrs = []
            for line in up.read().decode().splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    addrs.append(int(line, 16) if all(c in "0123456789abcdefABCDEF" for c in line) else int(line))
                except ValueError:
                    pass
            st.session_state["trace_addrs"] = addrs
            st.session_state["trace_meta"] = {
                "workload": up.name,
                "size": "uploaded",
                "length": len(addrs),
                "fmt": "decimal",
            }

    if "trace_addrs" in st.session_state:
        meta = st.session_state["trace_meta"]
        addrs = st.session_state["trace_addrs"]

        st.markdown("---")
        st.subheader("Trace Summary")
        if "trace_saved_files" in st.session_state:
            f1, f2 = st.session_state["trace_saved_files"]
            st.caption(f"Saved into traces/ folder: {f1} (with metadata header) and {f2} (+ index trace_metadata.csv)")
        m1, m2, m3 = st.columns(3)
        m1.metric("Workload", meta["workload"])
        m2.metric("Input size", meta["size"])
        m3.metric("Trace length (sampled)", f"{meta['length']:,}")

        st.markdown("**First 30 addresses**")
        sample = addrs[:30]
        st.code("\n".join(f"{a:08x}" for a in sample) if meta["fmt"] == "hex" else "\n".join(str(a) for a in sample))

        # Address fields preview table
        with st.expander("Address field breakdown for first 50 accesses (32 KB, 32 B block, 4-way cache)"):
            cap, blk, asc = 32768, 32, 4
            num_sets = (cap // blk) // asc
            off_bits = blk.bit_length() - 1
            idx_bits = num_sets.bit_length() - 1
            rows = []
            for a in addrs[:50]:
                offset = a & ((1 << off_bits) - 1)
                index = (a >> off_bits) & ((1 << idx_bits) - 1)
                tag = a >> (off_bits + idx_bits)
                rows.append({"address (hex)": hex(a), "offset": offset, "index (set)": index, "tag": tag})
            st.dataframe(pd.DataFrame(rows), width="stretch")

        buf = io.StringIO()
        for a in addrs:
            buf.write(f"{a:x}\n" if meta["fmt"] == "hex" else f"{a}\n")
        st.download_button(
            "⬇️ Download full trace",
            buf.getvalue(),
            file_name=f"trace_{meta['workload'].replace(' ', '_')}_{meta['size']}.txt",
            mime="text/plain",
        )

        st.markdown("---")
        st.subheader("Quick cache test on this trace")
        q1, q2, q3, q4 = st.columns(4)
        with q1:
            q_cap = st.selectbox("Cap", [8192, 16384, 32768], index=1, format_func=lambda x: f"{x//1024}KB", key="q_cap")
        with q2:
            q_blk = st.selectbox("Blk", [16, 32, 64], index=1, key="q_blk")
        with q3:
            q_assoc = st.selectbox("Assoc", [1, 2, 4, 8], index=2, key="q_assoc")
        with q4:
            q_pol = st.selectbox("Pol", ["LRU", "FIFO", "RANDOM"], key="q_pol")

        if st.button("Run quick simulation", key="quick_sim"):
            cache = CacheSimulator(q_cap, q_blk, q_assoc, q_pol)
            stats = run_trace(cache, addrs)
            st.write(stats)

# ------------------------------------------------------------------
# Footer
# ------------------------------------------------------------------
st.markdown("---")
st.caption(
    "Cache Simulator Lab • Direct-mapped / Set-associative / Fully-associative • "
    "LRU • FIFO • Random • 4 built-in workloads"
)
