"""Shared Matplotlib styling and CI plotting helpers for IEEE journal figures."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# IEEE Transactions column widths (inches)
IEEE_SINGLE_COL: Tuple[float, float] = (3.5, 2.55)
IEEE_DOUBLE_COL: Tuple[float, float] = (7.16, 2.8)

PROTOCOL_ORDER = ["B.A.T.M.A.N.", "AODV", "DSDV"]

PROTOCOL_STYLES: Dict[str, Dict[str, object]] = {
    "B.A.T.M.A.N.": {"color": "#0072B2", "marker": "o", "linestyle": "-"},
    "AODV": {"color": "#D55E00", "marker": "s", "linestyle": "--"},
    "DSDV": {"color": "#009E73", "marker": "^", "linestyle": "-."},
}

FALLBACK_PALETTE = [
    {"color": "#0072B2", "marker": "o", "linestyle": "-"},
    {"color": "#D55E00", "marker": "s", "linestyle": "--"},
    {"color": "#009E73", "marker": "^", "linestyle": "-."},
    {"color": "#CC79A7", "marker": "D", "linestyle": ":"},
    {"color": "#E69F00", "marker": "v", "linestyle": "-"},
]


def apply_ieee_style() -> None:
    """Apply clean publication-ready styling sized for IEEE two-column reports."""
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
            "font.size": 8.5,
            "axes.titlesize": 9.0,
            "axes.labelsize": 8.5,
            "xtick.labelsize": 8.0,
            "ytick.labelsize": 8.0,
            "legend.fontsize": 7.5,
            "axes.linewidth": 0.7,
            "grid.linewidth": 0.45,
            "grid.alpha": 0.45,
            "grid.linestyle": "--",
            "lines.linewidth": 1.35,
            "lines.markersize": 4.5,
            "savefig.dpi": 300,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def _style_for(label: object, idx: int) -> Dict[str, object]:
    key = str(label)
    if key in PROTOCOL_STYLES:
        return PROTOCOL_STYLES[key]
    return FALLBACK_PALETTE[idx % len(FALLBACK_PALETTE)]


def _ordered_hues(values: Sequence[object]) -> list:
    uniq = list(dict.fromkeys(values))
    ordered = [p for p in PROTOCOL_ORDER if p in uniq]
    remaining = [v for v in uniq if v not in ordered]
    try:
        remaining = sorted(remaining)
    except TypeError:
        pass
    return ordered + remaining


def save_figure(fig: plt.Figure, out_base: str | Path) -> Tuple[Path, Path]:
    """Save a figure as both PDF and 300 DPI PNG."""
    base = Path(out_base)
    base.parent.mkdir(parents=True, exist_ok=True)
    pdf_path = base.with_suffix(".pdf")
    png_path = base.with_suffix(".png")
    fig.savefig(pdf_path, bbox_inches="tight")
    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return pdf_path, png_path


def plot_ci_lines(
    summary_df: pd.DataFrame,
    x_col: str,
    metric: str,
    out_base: str | Path,
    *,
    hue_col: Optional[str] = None,
    hue_label: Optional[str] = None,
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None,
    title: Optional[str] = None,
    ylim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    figsize: Tuple[float, float] = IEEE_SINGLE_COL,
) -> Tuple[Path, Path]:
    """Plot mean +/- 95% CI error-bar lines and save PDF + PNG."""
    apply_ieee_style()
    mean_col = f"{metric}_mean"
    ci_col = f"{metric}_ci95"
    n_col = f"{metric}_n"

    fig, ax = plt.subplots(figsize=figsize)
    single_seed_detected = False

    if hue_col and hue_col in summary_df.columns:
        hues = _ordered_hues(summary_df[hue_col].dropna().tolist())
        for idx, h in enumerate(hues):
            sub = summary_df[summary_df[hue_col] == h].sort_values(x_col)
            sub = sub.dropna(subset=[mean_col])
            if sub.empty:
                continue
            yerr = sub[ci_col].fillna(0.0).to_numpy(dtype=float)
            if (sub[n_col] < 2).any():
                single_seed_detected = True
            style = _style_for(h, idx)
            ax.errorbar(
                sub[x_col],
                sub[mean_col],
                yerr=yerr,
                label=f"{hue_label} = {h}" if hue_label else str(h),
                capsize=3,
                elinewidth=0.95,
                capthick=0.85,
                **style,
            )
        # more than 3 entries would cover the data, so the legend goes above the axes
        place = {"loc": "lower center", "bbox_to_anchor": (0.5, 1.0), "ncol": 2} if len(hues) > 3 else {}
        ax.legend(frameon=True, framealpha=0.9, edgecolor="0.8", **place)
    else:
        sub = summary_df.sort_values(x_col).dropna(subset=[mean_col])
        if not sub.empty:
            yerr = sub[ci_col].fillna(0.0).to_numpy(dtype=float)
            if (sub[n_col] < 2).any():
                single_seed_detected = True
            style = FALLBACK_PALETTE[0]
            ax.errorbar(
                sub[x_col],
                sub[mean_col],
                yerr=yerr,
                capsize=3,
                elinewidth=0.95,
                capthick=0.85,
                **style,
            )

    x_vals = sorted(summary_df[x_col].dropna().unique().tolist())
    if len(x_vals) <= 8 and all(isinstance(v, (int, float, np.number)) for v in x_vals):
        ax.set_xticks(x_vals)

    ax.set_xlabel(xlabel or x_col)
    ax.set_ylabel(ylabel or metric)
    if title:
        ax.set_title(title)
    if ylim is not None:
        ax.set_ylim(*ylim)
    ax.grid(True)

    if single_seed_detected:
        ax.annotate(
            "Note: n < 2 at some points (CI undefined)",
            xy=(0.99, 0.02),
            xycoords="axes fraction",
            ha="right",
            va="bottom",
            fontsize=6.5,
            color="0.35",
        )

    fig.tight_layout()
    return save_figure(fig, out_base)


def plot_ci_bars(
    summary_df: pd.DataFrame,
    x_col: str,
    metric: str,
    out_base: str | Path,
    *,
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None,
    title: Optional[str] = None,
    ylim: Optional[Tuple[Optional[float], Optional[float]]] = None,
    figsize: Tuple[float, float] = IEEE_SINGLE_COL,
    points: Optional[pd.DataFrame] = None,
) -> Tuple[Path, Path]:
    """Plot categorical mean +/- 95% CI bar chart and save PDF + PNG.

    `points` = optional per-run table: draws each run as a dot and shows n in the tick label.
    """
    apply_ieee_style()
    mean_col = f"{metric}_mean"
    ci_col = f"{metric}_ci95"

    sub = summary_df.dropna(subset=[mean_col]).copy()
    if sub.empty:
        return save_figure(plt.figure(figsize=figsize), out_base)
    labels = _ordered_hues(sub[x_col].tolist())
    sub = sub.set_index(x_col).loc[labels].reset_index()

    fig, ax = plt.subplots(figsize=figsize)
    x_pos = np.arange(len(sub))
    colors = [_style_for(lbl, i)["color"] for i, lbl in enumerate(labels)]
    yerr = sub[ci_col].fillna(0.0).to_numpy(dtype=float)

    ax.bar(
        x_pos,
        sub[mean_col],
        yerr=yerr,
        width=0.55,
        color=colors,
        capsize=3,
        edgecolor="black",
        linewidth=0.6,
        error_kw={"elinewidth": 0.95, "capthick": 0.85},
    )
    tick_labels = [str(lbl) for lbl in labels]
    if points is not None:
        for i, lbl in enumerate(labels):
            vals = np.sort(points.loc[points[x_col] == lbl, metric].dropna())
            ax.scatter(i + np.linspace(-0.15, 0.15, vals.size), vals, s=7, color="0.15", alpha=0.6, linewidths=0, zorder=3)
            tick_labels[i] += f"\n(n = {vals.size})"
    ax.set_xticks(x_pos)
    ax.set_xticklabels(tick_labels)
    ax.set_xlabel(xlabel or x_col)
    ax.set_ylabel(ylabel or metric)
    if title:
        ax.set_title(title)
    if ylim is not None:
        ax.set_ylim(*ylim)
    ax.grid(True, axis="y")

    fig.tight_layout()
    return save_figure(fig, out_base)