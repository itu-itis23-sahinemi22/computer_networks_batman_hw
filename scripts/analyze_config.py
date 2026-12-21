#!/usr/bin/env python3
"""Compute baseline per-run metrics, 95% CI summary CSVs, and CI plots for a config."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from plot_style import plot_ci_bars, plot_ci_lines
from scave_loader import load_scalars
from stats_utils import summarize_ci

X_AXIS_DEFAULTS: Dict[str, Tuple[str, Optional[str]]] = {
    "Q3_Density": ("numHosts", "router"),
    "Q3_Mobility": ("maxSpeed", "router"),
    "Q3_OgmInterval": ("ogmInterval", None),
    "Q3_Failure": ("router", None),
    "Q1_Chain": ("ogmInterval", None),
    "Q1_Grid": ("ogmInterval", "windowSize"),
    "Q2_Asymmetric": ("asym", None),
}

AXIS_LABELS: Dict[str, str] = {
    "numHosts": "Number of Nodes",
    "maxSpeed": "Maximum Speed (m/s)",
    "ogmInterval": "OGM Interval (s)",
    "windowSize": "Window Size (OGMs)",
    "router": "Routing Protocol",
    "asym": "Asymmetric Penalty",
}

METRIC_META: Dict[str, Dict[str, object]] = {
    "pdr": {
        "ylabel": "Packet Delivery Ratio (PDR)",
        "ylim": (0.0, 1.05),
    },
    "delay_ms": {
        "ylabel": "Mean End-to-End Delay (ms)",
        "ylim": (0.0, None),
    },
    "overhead_bps": {
        "ylabel": "Routing Control Overhead (B/s)",
        "ylim": (0.0, None),
    },
    "norm_overhead": {
        "ylabel": "Normalized Overhead (Ctrl B / Data B)",
        "ylim": (0.0, None),
    },
}


def compute_baseline_metrics(
    meta_df: pd.DataFrame,
    scalars_df: pd.DataFrame,
    stats_df: pd.DataFrame,
) -> pd.DataFrame:
    """Extract warm-up-excluded UDP PDR, mean delay, and control overhead per run."""
    out = meta_df.copy()

    # 1. UDP application sent/received counts & bytes (@statistic -> warm-up excluded)
    app_mask = scalars_df["module"].str.contains(r"\.app\[\d+\]$", regex=True, na=False)
    app_sc = scalars_df[app_mask]

    sent_cnt = (
        app_sc[app_sc["name"] == "packetSent:count"]
        .groupby("run")["value"]
        .sum()
        .rename("udp_sent_pkts")
    )
    recv_cnt = (
        app_sc[app_sc["name"] == "packetReceived:count"]
        .groupby("run")["value"]
        .sum()
        .rename("udp_recv_pkts")
    )
    recv_bytes = (
        app_sc[app_sc["name"] == "packetReceived:sum(packetBytes)"]
        .groupby("run")["value"]
        .sum()
        .rename("udp_recv_bytes")
    )

    # 2. Weighted mean end-to-end delay across all receiving apps
    #    UdpSink records endToEndDelay:histogram; UdpBasicApp records rcvdPkLifetime:stats
    delay_names = {
        "endToEndDelay:histogram",
        "endToEndDelay:stats",
        "rcvdPkLifetime:stats",
        "rcvdPkLifetime:histogram",
    }
    delay_rows = stats_df[
        stats_df["module"].str.contains(r"\.app\[\d+\]$", regex=True, na=False)
        & stats_df["name"].isin(delay_names)
        & (stats_df["count"] > 0)
        & stats_df["mean"].notna()
    ].copy()
    if not delay_rows.empty:
        delay_rows["weighted_sum"] = delay_rows["count"] * delay_rows["mean"]
        delay_agg = delay_rows.groupby("run").agg(
            total_cnt=("count", "sum"),
            total_wsum=("weighted_sum", "sum"),
        )
        delay_ms = np.where(
            delay_agg["total_cnt"] > 0,
            (delay_agg["total_wsum"] / delay_agg["total_cnt"]) * 1000.0,
            np.nan,
        )
        delay_series = pd.Series(delay_ms, index=delay_agg.index, name="delay_ms")
    else:
        delay_series = pd.Series(dtype=float, name="delay_ms")

    # 3. Routing control overhead from overheadMeter
    oh_mask = scalars_df["module"].str.endswith(".overheadMeter", na=False)
    ctrl_bytes = (
        scalars_df[oh_mask & (scalars_df["name"] == "routingControlBytes:sum")]
        .groupby("run")["value"]
        .sum()
        .rename("ctrl_bytes")
    )
    ctrl_pkts = (
        scalars_df[oh_mask & (scalars_df["name"] == "routingControlPackets:count")]
        .groupby("run")["value"]
        .sum()
        .rename("ctrl_pkts")
    )

    for s in (sent_cnt, recv_cnt, recv_bytes, delay_series, ctrl_bytes, ctrl_pkts):
        out = out.merge(s, on="run", how="left")

    # Derived metrics
    out["pdr"] = np.where(
        out["udp_sent_pkts"] > 0,
        out["udp_recv_pkts"].fillna(0.0) / out["udp_sent_pkts"],
        np.nan,
    )
    out["overhead_bps"] = np.where(
        out["effective_duration_s"] > 0,
        out["ctrl_bytes"] / out["effective_duration_s"],
        np.nan,
    )
    out["norm_overhead"] = np.where(
        out["udp_recv_bytes"] > 0,
        out["ctrl_bytes"] / out["udp_recv_bytes"],
        np.nan,
    )
    return out


def infer_axes(config: str, meta_df: pd.DataFrame, x_override: Optional[str], hue_override: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if x_override:
        return x_override, hue_override

    if config in X_AXIS_DEFAULTS:
        x_col, hue_col = X_AXIS_DEFAULTS[config]
        if x_col not in meta_df.columns:
            x_col = None
        if hue_col and hue_col not in meta_df.columns:
            hue_col = None
        return x_col, (hue_override if hue_override is not None else hue_col)

    itervars = [c for c in meta_df.attrs.get("itervar_cols", []) if c in meta_df.columns]
    if not itervars:
        return None, None
    x_col = itervars[0]
    hue_col = hue_override if hue_override is not None else (itervars[1] if len(itervars) > 1 else None)
    return x_col, hue_col


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze OMNeT++ scalar CSV and generate 95% CI plots.")
    parser.add_argument("-c", "--config", required=True, help="OMNeT++ configuration name (e.g. Q3_Density)")
    parser.add_argument("--scalars", type=Path, default=None, help="Path to <Config>_scalars.csv")
    parser.add_argument("--summary-dir", type=Path, default=None, help="Directory for metrics & CI summary CSVs")
    parser.add_argument("--out-dir", type=Path, default=None, help="Output directory for PDF/PNG figures")
    parser.add_argument("--prefix", default="", help="Optional filename prefix for generated figures")
    parser.add_argument("--x", dest="x_col", default=None, help="Override x-axis iteration variable")
    parser.add_argument("--hue", dest="hue_col", default=None, help="Override grouping/legend variable")
    parser.add_argument(
        "--metrics",
        default="pdr,delay_ms,overhead_bps,norm_overhead",
        help="Comma-separated list of metrics to summarize and plot",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    scalars_csv = args.scalars or (repo_root / "simulations" / "results" / "csv" / f"{args.config}_scalars.csv")
    summary_dir = args.summary_dir or scalars_csv.parent
    out_dir = args.out_dir or (repo_root / "report" / "figures")

    meta_df, scalars_df, stats_df = load_scalars(scalars_csv)
    per_run_df = compute_baseline_metrics(meta_df, scalars_df, stats_df)

    requested_metrics = [m.strip() for m in args.metrics.split(",") if m.strip()]
    available_metrics = [
        m for m in requested_metrics if m in per_run_df.columns and per_run_df[m].notna().any()
    ]
    if not available_metrics:
        raise RuntimeError(f"None of the requested metrics ({requested_metrics}) have data in {scalars_csv}.")

    x_col, hue_col = infer_axes(args.config, meta_df, args.x_col, args.hue_col)
    group_cols: List[str] = [c for c in (hue_col, x_col) if c is not None]

    summary_df = summarize_ci(per_run_df, group_cols=group_cols, metric_cols=available_metrics)

    summary_dir.mkdir(parents=True, exist_ok=True)
    per_run_path = summary_dir / f"{args.config}_metrics.csv"
    summary_path = summary_dir / f"{args.config}_summary.csv"
    per_run_df.to_csv(per_run_path, index=False)
    summary_df.to_csv(summary_path, index=False)

    print(f"Wrote per-run metrics : {per_run_path}")
    print(f"Wrote 95% CI summary  : {summary_path}")
    print("\nSummary preview:")
    preview_cols = group_cols + [f"{m}_{suf}" for m in available_metrics for suf in ("n", "mean", "ci95")]
    print(summary_df[preview_cols].to_string(index=False))

    if x_col is None:
        print("No iteration variable found for x-axis; skipped plotting.")
        return

    # Decide between line plot (numeric sweep with >1 x points) and bar plot (single point or categorical)
    x_unique = summary_df[x_col].dropna().unique()
    is_numeric_x = pd.api.types.is_numeric_dtype(summary_df[x_col]) and not pd.api.types.is_bool_dtype(summary_df[x_col])
    use_bars = (not is_numeric_x) or (len(x_unique) == 1 and hue_col is None)

    # If only 1 x value exists but multiple protocols/hues exist, plot protocols as bars
    plot_x = x_col
    plot_hue = hue_col
    if len(x_unique) == 1 and hue_col is not None:
        use_bars = True
        plot_x = hue_col
        plot_hue = None

    for m in available_metrics:
        meta = METRIC_META.get(m, {})
        fname = f"{args.prefix}{args.config}_{m}"
        out_base = out_dir / fname
        if use_bars:
            pdf_p, png_p = plot_ci_bars(
                summary_df,
                x_col=plot_x,
                metric=m,
                out_base=out_base,
                xlabel=AXIS_LABELS.get(plot_x, plot_x),
                ylabel=str(meta.get("ylabel", m)),
                ylim=meta.get("ylim"),
            )
        else:
            pdf_p, png_p = plot_ci_lines(
                summary_df,
                x_col=plot_x,
                metric=m,
                hue_col=plot_hue,
                out_base=out_base,
                xlabel=AXIS_LABELS.get(plot_x, plot_x),
                ylabel=str(meta.get("ylabel", m)),
                ylim=meta.get("ylim"),
            )
        print(f"Generated figure      : {pdf_p} & {png_p}")


if __name__ == "__main__":
    main()