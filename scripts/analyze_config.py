#!/usr/bin/env python3
"""Compute per-run metrics, 95% CI summary CSVs, and CI plots for a config."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from metrics import compute_all_metrics
from plot_style import plot_ci_bars, plot_ci_lines
from scave_loader import load_scalars, load_vectors
from stats_utils import summarize_ci

X_AXIS_DEFAULTS: Dict[str, Tuple[str, Optional[str]]] = {
    "Q3_Density": ("numHosts", "router"),
    "Q3_Mobility": ("maxSpeed", "router"),
    "Q3_OgmInterval": ("ogmInterval", None),
    "Q3_OgmSpeed": ("ogmInterval", "maxSpeed"),
    "Q3_Failure": ("router", None),
    "Q1_Chain": ("ogmInterval", None),
    "Q1_Grid": ("ogmInterval", "windowSize"),
    "Q2_Asymmetric": ("asym", None),
}

CONFIG_DEFAULT_METRICS: Dict[str, List[str]] = {
    "Q1_Chain": ["route_convergence_time_s", "convergence_time_s", "overhead_bps_per_node"],
    "Q1_Diamond": ["pdr", "delay_ms", "overhead_bps"],
    "Q1_Grid": ["overhead_bps_per_node", "route_convergence_time_s", "route_changes_per_node_min"],
    "Q3_Density": ["pdr", "delay_ms", "overhead_bps", "norm_overhead", "route_changes_per_node_min"],
    "Q3_Mobility": ["pdr", "delay_ms", "overhead_bps", "norm_overhead", "route_changes_per_node_min"],
    "Q3_Failure": ["recovery_time_s", "pdr", "delay_ms", "overhead_bps", "norm_overhead", "route_changes_per_node_min"],
    "Q3_OgmInterval": ["pdr", "delay_ms", "overhead_bps", "norm_overhead", "route_changes_per_node_min"],
}

CONFIG_DEFAULT_METRICS["Q3_OgmSpeed"] = CONFIG_DEFAULT_METRICS["Q3_OgmInterval"]

# Iteration variables that are fixed (not recorded) in a config merged into the same export
MISSING_ITERVARS: Dict[str, Dict[str, float]] = {
    "Q3_OgmSpeed": {"maxSpeed": 5},  # Q3_OgmInterval runs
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
    "overhead_bps_per_node": {
        "ylabel": "Control Overhead per Node (B/s)",
        "ylim": (0.0, None),
    },
    "norm_overhead": {
        "ylabel": "Normalized Overhead (Ctrl B / Data B)",
        "ylim": (0.0, None),
    },
    "route_changes_per_node_min": {
        "ylabel": "Route Changes / Node / Min",
        "ylim": (0.0, None),
    },
    "convergence_time_s": {
        "ylabel": "Time Until All Nodes Known (s)",
        "ylim": (0.0, None),
    },
    "route_convergence_time_s": {
        "ylabel": "Time Until All Routes Exist (s)",
        "ylim": (0.0, None),
    },
    "recovery_time_s": {
        "ylabel": "Route Recovery Time (s)",
        "ylim": (0.0, None),
    },
}


def infer_axes(
    config: str,
    meta_df: pd.DataFrame,
    x_override: Optional[str],
    hue_override: Optional[str],
) -> Tuple[Optional[str], Optional[str]]:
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


def merge_static_mobility_point(
    meta_df: pd.DataFrame,
    scalars_df: pd.DataFrame,
    stats_df: pd.DataFrame,
    density_csv: str | Path,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Merge Q3_Density (numHosts == 30) runs into Q3_Mobility as maxSpeed = 0 m/s."""
    path = Path(density_csv)
    if not path.exists():
        print(
            f"Warning: Density scalars CSV not found at {path}; "
            "skipping 0 m/s static point for Q3_Mobility.",
            file=sys.stderr,
        )
        return meta_df, scalars_df, stats_df

    density_meta, density_scalars, density_stats = load_scalars(path)
    if "numHosts" not in density_meta.columns:
        print(
            f"Warning: 'numHosts' column missing in {path}; "
            "skipping 0 m/s static point for Q3_Mobility.",
            file=sys.stderr,
        )
        return meta_df, scalars_df, stats_df

    static_mask = pd.to_numeric(density_meta["numHosts"], errors="coerce") == 30
    static_meta = density_meta[static_mask].copy()

    if "router" in meta_df.columns and "router" in static_meta.columns:
        mobility_routers = set(meta_df["router"].dropna().unique())
        if mobility_routers:
            static_meta = static_meta[static_meta["router"].isin(mobility_routers)].copy()

    existing_runs = set(meta_df["run"].dropna().unique())
    static_meta = static_meta[~static_meta["run"].isin(existing_runs)].copy()

    if static_meta.empty:
        return meta_df, scalars_df, stats_df

    static_meta["maxSpeed"] = 0
    matched_runs = set(static_meta["run"])
    static_scalars = density_scalars[density_scalars["run"].isin(matched_runs)].copy()
    static_stats = density_stats[density_stats["run"].isin(matched_runs)].copy()

    itervar_cols = list(meta_df.attrs.get("itervar_cols", []))
    merged_meta = pd.concat([meta_df, static_meta], ignore_index=True)
    ms = pd.to_numeric(merged_meta["maxSpeed"], errors="coerce")
    if ms.notna().all() and (ms % 1 == 0).all():
        ms = ms.astype(int)
    merged_meta["maxSpeed"] = ms
    merged_meta.attrs["itervar_cols"] = itervar_cols

    merged_scalars = pd.concat([scalars_df, static_scalars], ignore_index=True)
    merged_stats = pd.concat([stats_df, static_stats], ignore_index=True)
    return merged_meta, merged_scalars, merged_stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze OMNeT++ scalar/vector CSVs and generate 95% CI plots.")
    parser.add_argument("-c", "--config", required=True, help="OMNeT++ configuration name (e.g. Q3_Density)")
    parser.add_argument("--scalars", type=Path, default=None, help="Path to <Config>_scalars.csv")
    parser.add_argument("--vectors", type=Path, default=None, help="Optional path to <Config>_vectors.csv")
    parser.add_argument("--failure-time", type=float, default=120.0, help="Shutdown time (s) for recovery metric")
    parser.add_argument("--baseline-vectors", type=Path, default=None,
                        help="Vectors CSV of the same runs without the failure; outages that also happen there are ignored")
    parser.add_argument("--summary-dir", type=Path, default=None, help="Directory for metrics & CI summary CSVs")
    parser.add_argument("--out-dir", type=Path, default=None, help="Output directory for PDF/PNG figures")
    parser.add_argument("--prefix", default="", help="Optional filename prefix for generated figures")
    parser.add_argument("--x", dest="x_col", default=None, help="Override x-axis iteration variable")
    parser.add_argument("--hue", dest="hue_col", default=None, help="Override grouping/legend variable")
    parser.add_argument(
        "--metrics",
        default=None,
        help="Comma-separated list of metrics to summarize and plot (defaults per config)",
    )
    parser.add_argument(
        "--density-scalars",
        type=Path,
        default=None,
        help="Optional Q3_Density_scalars.csv to merge numHosts=30 as 0 m/s for Q3_Mobility",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    scalars_csv = args.scalars or (repo_root / "simulations" / "results" / "csv" / f"{args.config}_scalars.csv")
    default_vectors_csv = scalars_csv.parent / f"{args.config}_vectors.csv"
    vectors_csv = args.vectors or (default_vectors_csv if default_vectors_csv.exists() else None)

    summary_dir = args.summary_dir or scalars_csv.parent
    out_dir = args.out_dir or (repo_root / "report" / "figures")

    meta_df, scalars_df, stats_df = load_scalars(scalars_csv)
    if args.config == "Q3_Mobility":
        density_csv = args.density_scalars or (scalars_csv.parent / "Q3_Density_scalars.csv")
        before_runs = len(meta_df)
        meta_df, scalars_df, stats_df = merge_static_mobility_point(
            meta_df, scalars_df, stats_df, density_csv
        )
        merged_runs = len(meta_df) - before_runs
        if merged_runs > 0:
            print(f"Merged 0 m/s runs     : {merged_runs} from {density_csv}")
    for col, value in MISSING_ITERVARS.get(args.config, {}).items():
        meta_df[col] = pd.to_numeric(meta_df[col].fillna(value), downcast="integer")
    vectors_df = None
    if vectors_csv is not None and vectors_csv.exists():
        _, vectors_df = load_vectors(vectors_csv)
        print(f"Loaded vectors        : {vectors_csv}")

    baseline = load_vectors(args.baseline_vectors) if args.baseline_vectors else None
    per_run_df = compute_all_metrics(
        meta_df,
        scalars_df,
        stats_df,
        vectors_df=vectors_df,
        failure_time=args.failure_time,
        baseline=baseline,
    )

    if args.metrics:
        requested_metrics = [m.strip() for m in args.metrics.split(",") if m.strip()]
    else:
        requested_metrics = CONFIG_DEFAULT_METRICS.get(
            args.config,
            ["pdr", "delay_ms", "overhead_bps", "norm_overhead", "route_changes_per_node_min"],
        )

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

    x_unique = summary_df[x_col].dropna().unique()
    is_numeric_x = pd.api.types.is_numeric_dtype(summary_df[x_col]) and not pd.api.types.is_bool_dtype(summary_df[x_col])
    use_bars = (not is_numeric_x) or (len(x_unique) == 1 and hue_col is None)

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
                points=per_run_df if m == "recovery_time_s" else None,
            )
        else:
            pdf_p, png_p = plot_ci_lines(
                summary_df,
                x_col=plot_x,
                metric=m,
                hue_col=plot_hue,
                hue_label=None if plot_hue == "router" else plot_hue,
                out_base=out_base,
                xlabel=AXIS_LABELS.get(plot_x, plot_x),
                ylabel=str(meta.get("ylabel", m)),
                ylim=meta.get("ylim"),
            )
        print(f"Generated figure      : {pdf_p} & {png_p}")


if __name__ == "__main__":
    main()