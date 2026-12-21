"""Statistical aggregation utilities (mean + Student-t 95% CI)."""

from __future__ import annotations

from typing import Iterable, List, Sequence

import numpy as np
import pandas as pd
from scipy import stats


def ci95_half_width(values: Iterable[float], confidence: float = 0.95) -> float:
    """Return Student-t confidence interval half-width, or NaN if n < 2."""
    arr = np.asarray(list(values), dtype=float)
    arr = arr[~np.isnan(arr)]
    n = arr.size
    if n < 2:
        return float("nan")
    sd = float(np.std(arr, ddof=1))
    if sd == 0.0:
        return 0.0
    t_crit = float(stats.t.ppf(0.5 + confidence / 2.0, df=n - 1))
    return t_crit * sd / np.sqrt(n)


def summarize_ci(
    df: pd.DataFrame,
    group_cols: Sequence[str],
    metric_cols: Sequence[str],
    confidence: float = 0.95,
) -> pd.DataFrame:
    """Aggregate per-run metrics into mean, std, n, and Student-t CI half-width.

    Output columns for each metric `m`:
        m_n, m_mean, m_std, m_ci95, m_ci_low, m_ci_high
    """
    valid_groups = [c for c in group_cols if c in df.columns]
    valid_metrics = [c for c in metric_cols if c in df.columns]
    if not valid_metrics:
        raise ValueError("No valid metric columns found in DataFrame.")

    if not valid_groups:
        groups = [((), df)]
    else:
        groups = list(df.groupby(valid_groups, dropna=False, sort=True))

    rows: List[dict] = []
    for key, grp in groups:
        row: dict = {}
        if valid_groups:
            key_tuple = key if isinstance(key, tuple) else (key,)
            for col, val in zip(valid_groups, key_tuple):
                row[col] = val

        for m in valid_metrics:
            vals = pd.to_numeric(grp[m], errors="coerce").dropna().to_numpy(dtype=float)
            n = int(vals.size)
            mean = float(np.mean(vals)) if n >= 1 else float("nan")
            sd = float(np.std(vals, ddof=1)) if n >= 2 else float("nan")
            hw = ci95_half_width(vals, confidence=confidence)
            row[f"{m}_n"] = n
            row[f"{m}_mean"] = mean
            row[f"{m}_std"] = sd
            row[f"{m}_ci95"] = hw
            row[f"{m}_ci_low"] = mean - hw if np.isfinite(hw) else float("nan")
            row[f"{m}_ci_high"] = mean + hw if np.isfinite(hw) else float("nan")

        rows.append(row)

    summary = pd.DataFrame(rows)
    if valid_groups:
        summary = summary.sort_values(valid_groups).reset_index(drop=True)
    return summary