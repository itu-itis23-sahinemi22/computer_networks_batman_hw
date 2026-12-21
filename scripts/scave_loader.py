"""Utilities for loading OMNeT++ opp_scavetool CSV-R exports."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

ROUTER_LABELS = {
    "batman_hw.batman.BatmanRouter": "B.A.T.M.A.N.",
    "inet.node.aodv.AodvRouter": "AODV",
    "inet.node.dsdv.DsdvRouter": "DSDV",
}

_TIME_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(ms|s|min)?\s*$", re.IGNORECASE)
_NUM_UNIT_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(?:s|ms|mps|m/s|m|B)?\s*$", re.IGNORECASE)


def _strip_quotes(val: str) -> str:
    s = str(val).strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        return s[1:-1]
    return s


def parse_time_seconds(val: object, default: float = 0.0) -> float:
    if pd.isna(val):
        return default
    m = _TIME_RE.match(_strip_quotes(str(val)))
    if not m:
        return default
    num = float(m.group(1))
    unit = (m.group(2) or "s").lower()
    if unit == "ms":
        return num / 1000.0
    if unit == "min":
        return num * 60.0
    return num


def parse_itervar_value(name: str, raw: object) -> object:
    if pd.isna(raw):
        return np.nan
    s = _strip_quotes(str(raw))
    if name == "router":
        return ROUTER_LABELS.get(s, s)
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    m = _NUM_UNIT_RE.match(s)
    if m:
        num = float(m.group(1))
        return int(num) if num.is_integer() else num
    return s


def extract_run_metadata(df: pd.DataFrame) -> pd.DataFrame:
    """Build a per-run metadata table from runattr, itervar, and config rows."""
    runs = pd.Index(df["run"].dropna().unique(), name="run")
    meta = pd.DataFrame(index=runs)

    # Core run attributes
    runattrs = df[df["type"] == "runattr"]
    if not runattrs.empty:
        piv = runattrs.pivot_table(
            index="run", columns="attrname", values="attrvalue", aggfunc="first"
        )
        for col in ("configname", "repetition", "seedset", "network"):
            if col in piv.columns:
                meta[col] = piv[col]
        if "repetition" in meta.columns:
            meta["repetition"] = pd.to_numeric(meta["repetition"], errors="coerce").astype("Int64")

    # Iteration variables
    itervars = df[df["type"] == "itervar"]
    itervar_cols = []
    if not itervars.empty:
        piv_iv = itervars.pivot_table(
            index="run", columns="attrname", values="attrvalue", aggfunc="first"
        )
        for col in piv_iv.columns:
            if col == "router":
                meta["router_raw"] = piv_iv[col].map(lambda x: _strip_quotes(x) if pd.notna(x) else np.nan)
            meta[col] = piv_iv[col].map(lambda x, c=col: parse_itervar_value(c, x))
            itervar_cols.append(col)

    # Config timing parameters for warm-up-adjusted rate calculations
    cfg = df[df["type"] == "config"]
    if not cfg.empty:
        piv_cfg = cfg.pivot_table(
            index="run", columns="attrname", values="attrvalue", aggfunc="first"
        )
        if "sim-time-limit" in piv_cfg.columns:
            meta["sim_time_limit_s"] = piv_cfg["sim-time-limit"].map(
                lambda x: parse_time_seconds(x, default=np.nan)
            )
        if "warmup-period" in piv_cfg.columns:
            meta["warmup_period_s"] = piv_cfg["warmup-period"].map(
                lambda x: parse_time_seconds(x, default=0.0)
            )

    if "sim_time_limit_s" not in meta.columns:
        meta["sim_time_limit_s"] = np.nan
    if "warmup_period_s" not in meta.columns:
        meta["warmup_period_s"] = 0.0
    else:
        meta["warmup_period_s"] = meta["warmup_period_s"].fillna(0.0)

    meta["effective_duration_s"] = meta["sim_time_limit_s"] - meta["warmup_period_s"]
    meta.attrs["itervar_cols"] = itervar_cols
    return meta.reset_index()


def load_scalars(csv_path: str | Path) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load an opp_scavetool CSV-R scalar export.

    Returns:
        meta_df:    One row per run with configname, repetition, itervar columns, timing.
        scalars_df: Scalar rows (type == 'scalar') with numeric 'value'.
        stats_df:   Statistic/histogram summary rows (type in {'statistic', 'histogram'}).
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Scalar CSV not found: {path}")

    df = pd.read_csv(path, low_memory=False)
    meta_df = extract_run_metadata(df)

    scalars_df = df[df["type"] == "scalar"][["run", "module", "name", "value"]].copy()
    scalars_df["value"] = pd.to_numeric(scalars_df["value"], errors="coerce")

    stat_cols = [c for c in ("run", "type", "module", "name", "count", "sumweights", "mean", "stddev", "min", "max") if c in df.columns]
    stats_df = df[df["type"].isin(["statistic", "histogram"])][stat_cols].copy()
    for col in ("count", "sumweights", "mean", "stddev", "min", "max"):
        if col in stats_df.columns:
            stats_df[col] = pd.to_numeric(stats_df[col], errors="coerce")

    return meta_df, scalars_df, stats_df


def load_vectors(csv_path: str | Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load an opp_scavetool CSV-R vector export with parsed numpy arrays."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Vector CSV not found: {path}")

    df = pd.read_csv(path, low_memory=False)
    meta_df = extract_run_metadata(df)

    vec_cols = [c for c in ("run", "module", "name", "vectime", "vecvalue") if c in df.columns]
    vectors_df = df[df["type"] == "vector"][vec_cols].copy()

    def _parse_arr(s: object) -> np.ndarray:
        if pd.isna(s) or not str(s).strip():
            return np.array([], dtype=float)
        return np.fromstring(str(s), sep=" ", dtype=float)

    if "vectime" in vectors_df.columns:
        vectors_df["times"] = vectors_df["vectime"].map(_parse_arr)
    if "vecvalue" in vectors_df.columns:
        vectors_df["values"] = vectors_df["vecvalue"].map(_parse_arr)

    return meta_df, vectors_df