#!/usr/bin/env python3
"""Matplotlib figure builders for the Cache Simulator Lab."""

import matplotlib.pyplot as plt


def build_single_experiment_figure(title: str, xlabel: str, labels: list, hit_rates: list, kind: str = "line"):
    """One clean figure with one plot for a single parameter experiment."""
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    positions = list(range(len(labels)))

    if kind == "bar":
        bars = ax.bar(positions, hit_rates, color=["#1f77b4", "#ff7f0e", "#d62728", "#2ca02c"][:len(positions)], edgecolor="black", width=0.55)
        for bar, val in zip(bars, hit_rates):
            ax.text(bar.get_x() + bar.get_width() / 2, val + 1.5, f"{val:.1f}%", ha="center", fontsize=10, fontweight="bold")
    else:
        ax.plot(positions, hit_rates, "o-", color="#1f77b4", linewidth=2.2, markersize=8)
        for x, val in zip(positions, hit_rates):
            ax.annotate(f"{val:.1f}%", (x, val), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9)

    ax.set_xticks(positions)
    ax.set_xticklabels([str(l) for l in labels])
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Hit Rate (%)")
    ax.set_title(title, fontweight="bold")
    ax.set_ylim(0, 108)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    return fig


def build_head_to_head_figure(wl_a: str, wl_b: str, hit_a: float, hit_b: float, input_label: str):
    """
    ONE single bar chart comparing the two variants on the SAME input size:
    Bar 1 = variant A hit rate, Bar 2 = variant B hit rate.
    """
    fig, ax = plt.subplots(figsize=(8.5, 5))
    labels = [wl_a, wl_b]
    vals = [hit_a, hit_b]
    bars = ax.bar(labels, vals, color=["#1f77b4", "#ff7f0e"], edgecolor="black", width=0.45)
    ax.set_ylabel("Hit Rate (%)")
    ax.set_ylim(0, 110)
    ax.set_title(f"Hit-Rate Comparison on the SAME Input ({input_label})", fontweight="bold")
    ax.grid(True, axis="y", alpha=0.3)
    for bar, v in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1.5,
            f"{v:.2f}%",
            ha="center",
            fontsize=13,
            fontweight="bold",
        )
    fig.tight_layout()
    return fig
