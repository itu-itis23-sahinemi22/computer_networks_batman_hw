"""Per-run metric extraction functions for BLG 422E B.A.T.M.A.N. IV experiments (Issue #9).

Each metric has a standalone function that accepts DataFrames loaded by `scave_loader.py`
and returns a run-indexed DataFrame or Series. Column names stay consistent across Q1–Q3
so downstream sweeps (#10, #12, #14, #15, #23) can merge and plot without glue code.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

# Fallback node counts for fixed-topology networks where numHosts is not an itervar
NETWORK_DEFAULT_NODES: Dict[str, int] = {
    "Q1_Chain": 6,
    "Q1_Diamond": 5,
    "Q1_Grid": 25,
    "Q2_Gateway": 8,
    "Q2_Asymmetric": 3,
}

DELAY_STAT_NAMES = {
    "endToEndDelay:histogram",
    "endToEndDelay:stats",
    "rcvdPkLifetime:stats",
    "rcvdPkLifetime:histogram",
}


def infer_num_nodes(
    meta_df: pd.DataFrame,
    scalars_df: Optional[pd.DataFrame] = None,
    vectors_df: Optional[pd.DataFrame] = None,
) -> pd.Series:
    """Infer the number of mesh/router nodes per run.

    Priority:
      1. `numHosts` column from iteration variables (Q3_Density).
      2. Known static network size from `network` runattr (Q1_*, Q2_*).
      3. Distinct router submodules in scalars/vectors (Q3_Mobility, Q3_Failure, Q3_OgmInterval).
    """
    runs = pd.Index(meta_df["run"], name="run")
    result = pd.Series(np.nan, index=runs, dtype=float, name="num_nodes")

    if "numHosts" in meta_df.columns:
        nh = pd.to_numeric(meta_df.set_index("run")["numHosts"], errors="coerce")
        result = result.fillna(nh.reindex(runs))

    if "network" in meta_df.columns:
        net_map = meta_df.set_index("run")["network"].map(NETWORK_DEFAULT_NODES).astype(float)
        result = result.fillna(net_map.reindex(runs))

    missing_runs = result[result.isna()].index
    if len(missing_runs) > 0:
        for df in (scalars_df, vectors_df):
            if df is None or df.empty or "module" not in df.columns:
                continue
            sub = df[df["run"].isin(missing_runs)]
            if sub.empty:
                continue
            extracted = sub["module"].str.extract(
                r"^[^.]+\.(host\[\d+\]|node\[\d+\]|gw|A|B|C1|C2|D)(?:\.|$)",
                expand=False,
            )
            valid = pd.DataFrame({"run": sub["run"], "node": extracted}).dropna()
            if not valid.empty:
                counts = valid.groupby("run")["node"].nunique().astype(float)
                result = result.fillna(counts.reindex(runs))
            missing_runs = result[result.isna()].index
            if len(missing_runs) == 0:
                break

    return result


# ---------------------------------------------------------------------------
# 1. Packet Delivery Ratio (PDR)
# ---------------------------------------------------------------------------
def compute_pdr(meta_df: pd.DataFrame, scalars_df: pd.DataFrame) -> pd.DataFrame:
    """Compute warm-up-excluded UDP PDR (received / sent packets) per run."""
    runs = pd.Index(meta_df["run"], name="run")
    out = pd.DataFrame(index=runs)

    if scalars_df is None or scalars_df.empty:
        for col in ("udp_sent_pkts", "udp_recv_pkts", "udp_recv_bytes", "pdr"):
            out[col] = np.nan
        return out

    app_mask = scalars_df["module"].str.contains(r"\.app\[\d+\]$", regex=True, na=False)
    app_sc = scalars_df[app_mask]

    out["udp_sent_pkts"] = (
        app_sc[app_sc["name"] == "packetSent:count"].groupby("run")["value"].sum()
    )
    out["udp_recv_pkts"] = (
        app_sc[app_sc["name"] == "packetReceived:count"].groupby("run")["value"].sum()
    )
    out["udp_recv_bytes"] = (
        app_sc[app_sc["name"] == "packetReceived:sum(packetBytes)"].groupby("run")["value"].sum()
    )

    out["pdr"] = np.where(
        out["udp_sent_pkts"] > 0,
        out["udp_recv_pkts"].fillna(0.0) / out["udp_sent_pkts"],
        np.nan,
    )
    return out


# ---------------------------------------------------------------------------
# 2. Mean End-to-End Delay
# ---------------------------------------------------------------------------
def compute_mean_delay(meta_df: pd.DataFrame, stats_df: pd.DataFrame) -> pd.Series:
    """Compute packet-weighted mean end-to-end delay (ms) across all receiving apps."""
    runs = pd.Index(meta_df["run"], name="run")
    if stats_df is None or stats_df.empty:
        return pd.Series(np.nan, index=runs, dtype=float, name="delay_ms")

    delay_rows = stats_df[
        stats_df["module"].str.contains(r"\.app\[\d+\]$", regex=True, na=False)
        & stats_df["name"].isin(DELAY_STAT_NAMES)
        & (stats_df["count"] > 0)
        & stats_df["mean"].notna()
    ].copy()

    if delay_rows.empty:
        return pd.Series(np.nan, index=runs, dtype=float, name="delay_ms")

    delay_rows["weighted_sum"] = delay_rows["count"] * delay_rows["mean"]
    agg = delay_rows.groupby("run").agg(
        total_cnt=("count", "sum"),
        total_wsum=("weighted_sum", "sum"),
    )
    delay_ms = np.where(
        agg["total_cnt"] > 0,
        (agg["total_wsum"] / agg["total_cnt"]) * 1000.0,
        np.nan,
    )
    series = pd.Series(delay_ms, index=agg.index, name="delay_ms")
    return series.reindex(runs)


# ---------------------------------------------------------------------------
# 3. Routing Control Overhead (B/s, B/s per node, and normalized overhead)
# ---------------------------------------------------------------------------
def compute_overhead(
    meta_df: pd.DataFrame,
    scalars_df: pd.DataFrame,
    num_nodes: Optional[pd.Series] = None,
) -> pd.DataFrame:
    """Compute network-wide overhead (B/s), per-node overhead (B/s), and normalized overhead."""
    runs = pd.Index(meta_df["run"], name="run")
    out = pd.DataFrame(index=runs)

    if scalars_df is None or scalars_df.empty:
        for col in ("ctrl_bytes", "ctrl_pkts", "overhead_bps", "overhead_bps_per_node", "norm_overhead"):
            out[col] = np.nan
        return out

    oh_mask = scalars_df["module"].str.endswith(".overheadMeter", na=False)
    out["ctrl_bytes"] = (
        scalars_df[oh_mask & (scalars_df["name"] == "routingControlBytes:sum")]
        .groupby("run")["value"]
        .sum()
    )
    out["ctrl_pkts"] = (
        scalars_df[oh_mask & (scalars_df["name"] == "routingControlPackets:count")]
        .groupby("run")["value"]
        .sum()
    )

    app_mask = scalars_df["module"].str.contains(r"\.app\[\d+\]$", regex=True, na=False)
    recv_bytes = (
        scalars_df[app_mask & (scalars_df["name"] == "packetReceived:sum(packetBytes)")]
        .groupby("run")["value"]
        .sum()
        .reindex(runs)
    )

    duration = meta_df.set_index("run")["effective_duration_s"].reindex(runs)
    nodes = (
        num_nodes.reindex(runs)
        if num_nodes is not None
        else infer_num_nodes(meta_df, scalars_df=scalars_df).reindex(runs)
    )

    out["overhead_bps"] = np.where(duration > 0, out["ctrl_bytes"] / duration, np.nan)
    out["overhead_bps_per_node"] = np.where(
        (duration > 0) & (nodes > 0),
        out["overhead_bps"] / nodes,
        np.nan,
    )
    out["norm_overhead"] = np.where(
        recv_bytes > 0,
        out["ctrl_bytes"] / recv_bytes,
        np.nan,
    )
    return out


# ---------------------------------------------------------------------------
# 4. Convergence Time (Q1_Chain)
# ---------------------------------------------------------------------------
def compute_convergence_time(
    meta_df: pd.DataFrame,
    vectors_df: Optional[pd.DataFrame],
    num_nodes: Optional[pd.Series] = None,
) -> pd.Series:
    """First simulation time when ALL N nodes simultaneously have originatorCount >= N - 1."""
    runs = pd.Index(meta_df["run"], name="run")
    out = pd.Series(np.nan, index=runs, dtype=float, name="convergence_time_s")

    if vectors_df is None or vectors_df.empty:
        return out

    nodes = (
        num_nodes.reindex(runs)
        if num_nodes is not None
        else infer_num_nodes(meta_df, vectors_df=vectors_df).reindex(runs)
    )

    oc_df = vectors_df[vectors_df["name"] == "originatorCount:vector"]
    if oc_df.empty:
        return out

    for run_id, grp in oc_df.groupby("run"):
        if run_id not in out.index:
            continue
        n_val = nodes.loc[run_id]
        if pd.isna(n_val) or int(n_val) < 2:
            continue
        n_nodes = int(n_val)
        target = n_nodes - 1

        # All N nodes must report originatorCount; otherwise at least one stays at 0
        modules = grp["module"].unique()
        if len(modules) < n_nodes:
            continue

        # Build chronological event stream across all nodes
        events = []
        for _, row in grp.iterrows():
            times = row["times"]
            vals = row["values"]
            if len(times) == 0:
                continue
            mod = row["module"]
            for t, v in zip(times, vals):
                events.append((float(t), mod, float(v)))

        if not events:
            continue
        events.sort(key=lambda x: x[0])

        state: Dict[str, float] = {m: 0.0 for m in modules}
        idx = 0
        total_events = len(events)
        while idx < total_events:
            t_cur = events[idx][0]
            while idx < total_events and events[idx][0] == t_cur:
                _, mod, val = events[idx]
                state[mod] = val
                idx += 1
            if sum(1 for v in state.values() if v >= target) >= n_nodes:
                out.loc[run_id] = t_cur
                break

    return out


def compute_route_convergence_time(
    meta_df: pd.DataFrame,
    vectors_df: Optional[pd.DataFrame],
    num_nodes: Optional[pd.Series] = None,
) -> pd.Series:
    """First simulation time when ALL N nodes have a route to every other node.

    The route count of a node is rebuilt from `routeChanged` (0 = add, 1 = change, 2 = remove).
    """
    if vectors_df is not None and not vectors_df.empty:
        vectors_df = vectors_df[vectors_df["name"] == "routeChanged:vector"].copy()
        vectors_df["values"] = vectors_df["values"].map(
            lambda v: np.cumsum(np.where(v == 0, 1, np.where(v == 2, -1, 0)))
        )
        vectors_df["name"] = "originatorCount:vector"
    return compute_convergence_time(meta_df, vectors_df, num_nodes).rename("route_convergence_time_s")


# ---------------------------------------------------------------------------
# 5. Route Recovery Time (Q3_Failure)
# ---------------------------------------------------------------------------
# Preference order for delivery timestamp vectors at sink apps
DELIVERY_VECTORS = [
    "endToEndDelay:vector",
    "rcvdPkLifetime:vector",
    "packetReceived:vector",
    "packetReceived:vector(packetBytes)",
]


def _outage_end(
    times: np.ndarray,
    failure_time: float,
    pre_window: float,
    min_pre_packets: int,
    gap_threshold: float,
    inflight_grace: float,
) -> Optional[float]:
    """End of the outage that starts at `failure_time`: None = no outage, inf = never ends.

    A flow that is already silent for `gap_threshold` at `failure_time` has no outage caused by it.
    """
    pre = times[(times >= failure_time - pre_window) & (times <= failure_time)]
    if pre.size < min_pre_packets or failure_time - pre[-1] >= gap_threshold:
        return None
    tail = np.append(times[times >= pre[-1]], np.inf)
    for t_a, t_b in zip(tail[:-1], tail[1:]):
        if t_a > failure_time + inflight_grace:
            return None
        if t_b - max(t_a, failure_time) >= gap_threshold:
            return float(t_b)
    return None


def compute_outages(
    vectors_df: pd.DataFrame,
    failure_time: float = 120.0,
    pre_window: float = 10.0,
    min_pre_packets: int = 5,
    gap_threshold: float = 0.25,  # s, 2 or more lost CBR packets
    inflight_grace: float = 0.1,  # s, one CBR interval
) -> pd.DataFrame:
    """One row per (run, sink app); outage_end is None if the flow has no outage at `failure_time`."""
    apps = vectors_df[
        vectors_df["module"].str.contains(r"\.app\[\d+\]$", regex=True, na=False)
        & vectors_df["name"].isin(DELIVERY_VECTORS)
    ]
    rows = []
    for (run_id, module), grp in apps.groupby(["run", "module"]):
        name = next(n for n in DELIVERY_VECTORS if (grp["name"] == n).any())
        times = np.sort(np.concatenate(list(grp.loc[grp["name"] == name, "times"])))
        end = _outage_end(times, failure_time, pre_window, min_pre_packets, gap_threshold, inflight_grace)
        rows.append({"run": run_id, "module": module, "outage_end": end})
    out = pd.DataFrame(rows, columns=["run", "module", "outage_end"])
    out["outage_end"] = out["outage_end"].astype(float)  # None -> NaN
    return out


def compute_recovery_time(
    meta_df: pd.DataFrame,
    vectors_df: Optional[pd.DataFrame],
    failure_time: float = 120.0,
    baseline: Optional[Tuple[pd.DataFrame, pd.DataFrame]] = None,
    **outage_args: float,
) -> pd.DataFrame:
    """Compute route recovery time (s) after a node shutdown at `failure_time`.

    A flow is affected if it was active before the failure and then has an outage (see `_outage_end`).
    Recovery time = first delivery after the outage - failure_time.
    `baseline` = (meta, vectors) of the same runs without the failure: a flow that has an outage at
    `failure_time` there too (same router, seed and sink) is not counted.
    """
    runs = pd.Index(meta_df["run"], name="run")
    out = pd.DataFrame(index=runs)
    for col in ("recovery_time_s", "recovery_time_max_s", "affected_flows", "recovered_flows"):
        out[col] = np.nan
    if vectors_df is None or vectors_df.empty:
        return out

    flows = compute_outages(vectors_df, failure_time, **outage_args)
    if baseline is not None:
        keys = ["router", "repetition", "module"]
        flows = flows.merge(meta_df[["run", "router", "repetition"]], on="run")
        base = compute_outages(baseline[1], failure_time, **outage_args)
        base = base.dropna(subset=["outage_end"]).merge(baseline[0][["run", "router", "repetition"]], on="run")
        natural = flows.set_index(keys).index.isin(base.set_index(keys).index)
        flows.loc[natural, "outage_end"] = np.nan

    for run_id, grp in flows.groupby("run"):
        if run_id not in out.index:
            continue
        ends = grp["outage_end"].dropna()
        rec = ends[np.isfinite(ends)] - failure_time
        out.loc[run_id, "affected_flows"] = float(ends.size)
        out.loc[run_id, "recovered_flows"] = float(rec.size)
        if rec.size:
            out.loc[run_id, "recovery_time_s"] = float(rec.mean())
            out.loc[run_id, "recovery_time_max_s"] = float(rec.max())
    return out


# ---------------------------------------------------------------------------
# 6. Route Changes per Node per Minute (B.A.T.M.A.N. and DSDV)
# ---------------------------------------------------------------------------
def compute_route_changes(
    meta_df: pd.DataFrame,
    scalars_df: pd.DataFrame,
    num_nodes: Optional[pd.Series] = None,
) -> pd.DataFrame:
    """Compute route changes per node per minute for B.A.T.M.A.N. and DSDV.

    - B.A.T.M.A.N.: sum of `routeChanged:count` across all `*.batman` modules.
    - DSDV: `routeTableChanges:count` from `*.routeChangeMeter` (plus add/mod/del diagnostics).
    - AODV: NaN (not requested by the assignment specification).
    """
    runs = pd.Index(meta_df["run"], name="run")
    out = pd.DataFrame(index=runs)
    for col in (
        "route_changes_total",
        "route_changes_per_node_min",
        "route_table_added",
        "route_table_modified",
        "route_table_deleted",
    ):
        out[col] = np.nan

    if scalars_df is None or scalars_df.empty:
        return out

    batman_rc = (
        scalars_df[
            scalars_df["module"].str.endswith(".batman", na=False)
            & (scalars_df["name"] == "routeChanged:count")
        ]
        .groupby("run")["value"]
        .sum()
    )

    rcm_mask = scalars_df["module"].str.endswith(".routeChangeMeter", na=False)
    dsdv_total = (
        scalars_df[rcm_mask & (scalars_df["name"] == "routeTableChanges:count")]
        .groupby("run")["value"]
        .sum()
    )
    dsdv_add = (
        scalars_df[rcm_mask & (scalars_df["name"] == "routeTableAdded:count")]
        .groupby("run")["value"]
        .sum()
    )
    dsdv_mod = (
        scalars_df[rcm_mask & (scalars_df["name"] == "routeTableModified:count")]
        .groupby("run")["value"]
        .sum()
    )
    dsdv_del = (
        scalars_df[rcm_mask & (scalars_df["name"] == "routeTableDeleted:count")]
        .groupby("run")["value"]
        .sum()
    )

    meta_idx = meta_df.set_index("run")
    nodes = (
        num_nodes.reindex(runs)
        if num_nodes is not None
        else infer_num_nodes(meta_df, scalars_df=scalars_df).reindex(runs)
    )
    duration = meta_idx["effective_duration_s"].reindex(runs)
    routers = meta_idx["router"] if "router" in meta_idx.columns else pd.Series(np.nan, index=runs)

    for run_id in runs:
        proto = str(routers.loc[run_id]) if pd.notna(routers.loc[run_id]) else ""
        total_changes = np.nan

        if proto == "DSDV":
            if run_id in dsdv_total.index:
                total_changes = float(dsdv_total.loc[run_id])
            if run_id in dsdv_add.index:
                out.loc[run_id, "route_table_added"] = float(dsdv_add.loc[run_id])
            if run_id in dsdv_mod.index:
                out.loc[run_id, "route_table_modified"] = float(dsdv_mod.loc[run_id])
            if run_id in dsdv_del.index:
                out.loc[run_id, "route_table_deleted"] = float(dsdv_del.loc[run_id])
        elif proto == "AODV":
            total_changes = np.nan
        else:
            # Explicit B.A.T.M.A.N. or B.A.T.M.A.N.-only configs (Q1_*, Q3_OgmInterval)
            if run_id in batman_rc.index:
                total_changes = float(batman_rc.loc[run_id])

        out.loc[run_id, "route_changes_total"] = total_changes
        n_val = nodes.loc[run_id]
        dur_val = duration.loc[run_id]
        if pd.notna(total_changes) and pd.notna(n_val) and n_val > 0 and pd.notna(dur_val) and dur_val > 0:
            out.loc[run_id, "route_changes_per_node_min"] = total_changes / (n_val * (dur_val / 60.0))

    return out


# ---------------------------------------------------------------------------
# Combined Helper for analyze_config.py
# ---------------------------------------------------------------------------
def compute_all_metrics(
    meta_df: pd.DataFrame,
    scalars_df: pd.DataFrame,
    stats_df: pd.DataFrame,
    vectors_df: Optional[pd.DataFrame] = None,
    failure_time: float = 120.0,
    baseline: Optional[Tuple[pd.DataFrame, pd.DataFrame]] = None,
) -> pd.DataFrame:
    """Compute all applicable scalar and vector metrics for a configuration."""
    out = meta_df.copy()
    nodes = infer_num_nodes(meta_df, scalars_df=scalars_df, vectors_df=vectors_df)
    out = out.merge(nodes, on="run", how="left")

    pdr_df = compute_pdr(meta_df, scalars_df)
    delay_s = compute_mean_delay(meta_df, stats_df)
    oh_df = compute_overhead(meta_df, scalars_df, num_nodes=nodes)
    rc_df = compute_route_changes(meta_df, scalars_df, num_nodes=nodes)

    for part in (pdr_df, delay_s, oh_df, rc_df):
        out = out.merge(part, on="run", how="left")

    if vectors_df is not None and not vectors_df.empty:
        conv_s = compute_convergence_time(meta_df, vectors_df, num_nodes=nodes)
        rec_df = compute_recovery_time(meta_df, vectors_df, failure_time=failure_time, baseline=baseline)
        out = out.merge(conv_s, on="run", how="left")
        out = out.merge(compute_route_convergence_time(meta_df, vectors_df, num_nodes=nodes), on="run", how="left")
        out = out.merge(rec_df, on="run", how="left")

    return out