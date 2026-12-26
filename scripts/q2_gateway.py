#!/usr/bin/env python3
"""Q2.1: Analyze HNA routing tables, ping delivery, and gateway shutdown in Q2_Gateway.

Expected inputs (generated via scripts/run.sh and scripts/export.sh):
  simulations/results/Q2_Gateway-*.out
  simulations/results/csv/Q2_Gateway_scalars.csv
  simulations/results/csv/Q2_Gateway_vectors.csv

To regenerate:
  scripts/run.sh -c Q2_Gateway -- --cmdenv-express-mode=false --cmdenv-redirect-output=true \\
      '--**.batman.cmdenv-log-level=info' '--**.ipv4.routingTable.cmdenv-log-level=info' \\
      '--**.cmdenv-log-level=off'
  scripts/export.sh -c Q2_Gateway
  scripts/export.sh -c Q2_Gateway --vectors-only \\
      -f 'name=~"rtt:vector" OR name=~"pingTxSeq:vector" OR name=~"pingRxSeq:vector" OR name=~"controlBytesSent:vector" OR name=~"originatorCount:vector" OR name=~"routeChanged:vector"'
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from plot_style import IEEE_SINGLE_COL, apply_ieee_style, save_figure
from scave_loader import load_scalars, load_vectors
from stats_utils import ci95_half_width

SHUTDOWN_TIME = 60.0
STEADY_TIME = 55.0
AFTER_TIMEOUT_TIME = 80.0
NODE_NAMES = {
    "10.0.0.1": "node[0]",
    "10.0.0.2": "node[1]",
    "10.0.0.3": "node[2]",
    "10.0.0.4": "node[3]",
    "10.0.0.5": "node[4]",
    "10.0.0.6": "node[5]",
    "10.0.0.7": "node[6]",
    "10.0.0.8": "gw",
}

EVENT_RE = re.compile(r"^\*\* Event #\d+\s+t=(\S+).*? in Q2_Gateway\.([^.\s]+)\.batman")
ROUTE_RE = re.compile(r"Route to ([\d.]+) (added via|changed to) ([\d.]+), tq=(\d+)")
HNA_ADD_RE = re.compile(r"HNA route to ([\d.]+/\d+) via ([\d.]+)")
HNA_REM_RE = re.compile(r"HNA route to ([\d.]+/\d+) removed")
TIMEOUT_RE = re.compile(r"Originator ([\d.]+) timed out")


def parse_batman_log(path: Path) -> dict:
    """Parse Batman EV_INFO route/HNA events from a Q2_Gateway .out log."""
    # node -> {dest -> (gateway, tq)} for /32 and {prefix -> gateway} for HNA
    host_tables: Dict[str, Dict[str, Tuple[str, int]]] = {}
    hna_tables: Dict[str, Dict[str, str]] = {}

    snapshots: Dict[str, Dict[str, object]] = {}
    gw_hna_installed: Dict[str, float] = {}
    gw_timeout: Dict[str, float] = {}
    gw_hna_removed: Dict[str, float] = {}

    def take_snapshot(label: str) -> None:
        if label in snapshots:
            return
        snapshots[label] = {
            "host": dict(host_tables.get("node[4]", {})),
            "hna": dict(hna_tables.get("node[4]", {})),
        }

    t = 0.0
    node = ""
    with path.open(errors="replace") as f:
        for line in f:
            if line.startswith("** Event"):
                m = EVENT_RE.match(line)
                if m:
                    new_t = float(m.group(1))
                    if t < STEADY_TIME <= new_t:
                        take_snapshot("before")
                    if t < AFTER_TIMEOUT_TIME <= new_t:
                        take_snapshot("after")
                    t = new_t
                    node = m.group(2)
                else:
                    node = ""
                continue

            if not node:
                continue

            if m := ROUTE_RE.search(line):
                dest, _, gw, tq = m.groups()
                host_tables.setdefault(node, {})[dest] = (gw, int(tq))
            elif m := HNA_ADD_RE.search(line):
                prefix, gw = m.groups()
                hna_tables.setdefault(node, {})[prefix] = gw
                if node not in gw_hna_installed:
                    gw_hna_installed[node] = t
            elif m := HNA_REM_RE.search(line):
                prefix = m.group(1)
                hna_tables.get(node, {}).pop(prefix, None)
                if node not in gw_hna_removed:
                    gw_hna_removed[node] = t
            elif m := TIMEOUT_RE.search(line):
                orig = m.group(1)
                host_tables.get(node, {}).pop(orig, None)
                if orig == "10.0.0.8" and node not in gw_timeout:
                    gw_timeout[node] = t

    take_snapshot("before")
    take_snapshot("after")

    return {
        "node4_before_host": snapshots["before"]["host"],
        "node4_before_hna": snapshots["before"]["hna"],
        "node4_after_host": snapshots["after"]["host"],
        "node4_after_hna": snapshots["after"]["hna"],
        "node4_hna_installed_s": gw_hna_installed.get("node[4]", float("nan")),
        "node0_hna_installed_s": gw_hna_installed.get("node[0]", float("nan")),
        "node4_gw_timeout_s": gw_timeout.get("node[4]", float("nan")),
        "node0_gw_timeout_s": gw_timeout.get("node[0]", float("nan")),
        "node4_hna_removed_s": gw_hna_removed.get("node[4]", float("nan")),
        "node0_hna_removed_s": gw_hna_removed.get("node[0]", float("nan")),
    }


def format_routing_table(host_routes: Dict[str, Tuple[str, int]], hna_routes: Dict[str, str]) -> str:
    rows: List[Tuple[str, str, str, str, str]] = []
    for dest in sorted(host_routes, key=lambda ip: tuple(int(o) for o in ip.split("."))):
        gw, _ = host_routes[dest]
        rows.append((f"{dest}/32", "255.255.255.255", gw, "wlan0", f"MANET ({NODE_NAMES.get(dest, '?')} via {NODE_NAMES.get(gw, '?')})"))
    for prefix in sorted(hna_routes):
        gw = hna_routes[prefix]
        net, plen = prefix.split("/")
        mask_int = (0xFFFFFFFF << (32 - int(plen))) & 0xFFFFFFFF if int(plen) > 0 else 0
        mask = ".".join(str((mask_int >> s) & 0xFF) for s in (24, 16, 8, 0))
        rows.append((f"{net}/{plen}", mask, gw, "wlan0", f"MANET HNA (via {NODE_NAMES.get(gw, '?')})"))

    header = f"{'Destination':<16} {'Netmask':<16} {'Gateway':<10} {'Iface':<6} Notes"
    sep = "-" * len(header)
    lines = [header, sep]
    for dest, mask, gw, iface, note in rows:
        lines.append(f"{dest:<16} {mask:<16} {gw:<10} {iface:<6} {note}")
    return "\n".join(lines)


def analyze_vectors(vec_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Dict[int, int]]]:
    """Compute per-run ping metrics, per-second RTT timeline, and control packet sizes."""
    ping_rows = []
    rtt_by_sec: Dict[int, List[float]] = {}
    delivery_by_sec: Dict[int, List[float]] = {}
    ctrl_sizes: Dict[str, Dict[int, int]] = {"gw": {}, "mesh": {}}

    for run_id, grp in vec_df.groupby("run"):
        tx_rows = grp[(grp["module"].str.endswith("node[0].app[0]")) & (grp["name"] == "pingTxSeq:vector")]
        rx_rows = grp[(grp["module"].str.endswith("node[0].app[0]")) & (grp["name"] == "pingRxSeq:vector")]
        rtt_rows = grp[(grp["module"].str.endswith("node[0].app[0]")) & (grp["name"] == "rtt:vector")]

        tx_times = tx_rows.iloc[0]["times"] if not tx_rows.empty else np.array([])
        rx_times = rx_rows.iloc[0]["times"] if not rx_rows.empty else np.array([])
        rtt_times = rtt_rows.iloc[0]["times"] if not rtt_rows.empty else np.array([])
        rtt_vals_ms = (rtt_rows.iloc[0]["values"] * 1000.0) if not rtt_rows.empty else np.array([])

        tx_before = int(np.sum(tx_times < SHUTDOWN_TIME))
        tx_after = int(np.sum(tx_times >= SHUTDOWN_TIME))
        rx_before = int(np.sum(rx_times < SHUTDOWN_TIME))
        rx_after = int(np.sum(rx_times >= SHUTDOWN_TIME))
        last_reply_s = float(rx_times.max()) if rx_times.size else float("nan")
        mean_rtt_ms = float(np.mean(rtt_vals_ms)) if rtt_vals_ms.size else float("nan")

        ping_rows.append({
            "run": run_id,
            "tx_total": int(tx_times.size),
            "tx_before_60": tx_before,
            "tx_after_60": tx_after,
            "rx_before_60": rx_before,
            "rx_after_60": rx_after,
            "last_reply_s": last_reply_s,
            "mean_rtt_ms": mean_rtt_ms,
        })

        # Bucket per-second delivery (t = 20..99 s) and RTT
        rx_secs = set(int(np.floor(x)) for x in rx_times)
        for sec in range(20, 100):
            delivery_by_sec.setdefault(sec, []).append(1.0 if sec in rx_secs else 0.0)
        for rt, rv in zip(rtt_times, rtt_vals_ms):
            sec = int(np.floor(rt))
            if 20 <= sec < 100:
                rtt_by_sec.setdefault(sec, []).append(float(rv))

        # Control packet sizes
        cb_rows = grp[grp["name"] == "controlBytesSent:vector"]
        for _, r in cb_rows.iterrows():
            bucket = "gw" if ".gw.batman" in r["module"] else "mesh"
            vals, cnts = np.unique(r["values"].astype(int), return_counts=True)
            for v, c in zip(vals, cnts):
                ctrl_sizes[bucket][int(v)] = ctrl_sizes[bucket].get(int(v), 0) + int(c)

    timeline_rows = []
    for sec in range(20, 100):
        deliv = delivery_by_sec.get(sec, [])
        rtts = rtt_by_sec.get(sec, [])
        timeline_rows.append({
            "time_s": sec,
            "delivery_pct": 100.0 * float(np.mean(deliv)) if deliv else float("nan"),
            "rtt_mean_ms": float(np.mean(rtts)) if rtts else float("nan"),
            "rtt_ci95_ms": ci95_half_width(rtts) if len(rtts) >= 2 else 0.0,
        })

    return pd.DataFrame(ping_rows), pd.DataFrame(timeline_rows), ctrl_sizes


def plot_ping_timeline(
    timeline_df: pd.DataFrame,
    timeout_mean_s: float,
    out_base: Path,
) -> Tuple[Path, Path]:
    apply_ieee_style()
    fig, ax1 = plt.subplots(figsize=IEEE_SINGLE_COL)

    # Top/primary axis: ping RTT (mean ± 95% CI)
    rtt_sub = timeline_df.dropna(subset=["rtt_mean_ms"])
    ax1.errorbar(
        rtt_sub["time_s"],
        rtt_sub["rtt_mean_ms"],
        yerr=rtt_sub["rtt_ci95_ms"].fillna(0.0),
        color="#0072B2",
        marker="o",
        markersize=2.8,
        linewidth=1.0,
        capsize=1.8,
        elinewidth=0.7,
        label="Ping RTT (ms)",
        zorder=3,
    )
    ax1.set_xlabel("Simulation Time (s)")
    ax1.set_ylabel("Round-Trip Time (ms)", color="#0072B2")
    ax1.tick_params(axis="y", labelcolor="#0072B2")
    ax1.set_xlim(19, 100)
    ax1.set_ylim(0, max(10.0, float((rtt_sub["rtt_mean_ms"] + rtt_sub["rtt_ci95_ms"]).max()) * 1.35))
    ax1.grid(True)

    # Secondary axis: reply delivery (%)
    ax2 = ax1.twinx()
    ax2.step(
        timeline_df["time_s"],
        timeline_df["delivery_pct"],
        where="post",
        color="#009E73",
        linewidth=1.2,
        linestyle="-",
        alpha=0.85,
        label="Reply delivery (%)",
        zorder=2,
    )
    ax2.set_ylabel("Reply Delivery (%)", color="#009E73")
    ax2.tick_params(axis="y", labelcolor="#009E73")
    ax2.set_ylim(-5, 112)

    # Event markers
    ax1.axvline(SHUTDOWN_TIME, color="#D55E00", linestyle="--", linewidth=1.1, label="gw shutdown (60 s)")
    if np.isfinite(timeout_mean_s):
        ax1.axvline(timeout_mean_s, color="#CC79A7", linestyle=":", linewidth=1.2,
                    label=f"HNA removed ({timeout_mean_s:.1f} s)")

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper right",
               bbox_to_anchor=(0.98, 0.96), fontsize=6.4, frameon=True, framealpha=0.95, edgecolor="0.8")

    fig.tight_layout()
    return save_figure(fig, out_base)


def fmt_ci(series: pd.Series, digits: int = 2) -> str:
    vals = pd.to_numeric(series, errors="coerce").dropna()
    if vals.empty:
        return "n/a"
    hw = ci95_half_width(vals)
    hw_str = f"{hw:.{digits}f}" if np.isfinite(hw) else "n/a"
    return f"{vals.mean():.{digits}f} ± {hw_str}"


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results-dir", type=Path, default=repo_root / "simulations" / "results")
    parser.add_argument("--out-base", type=Path, default=repo_root / "report" / "figures" / "Q2_Gateway_ping_timeline")
    args = parser.parse_args()

    out_files = sorted(args.results_dir.glob("Q2_Gateway-*.out"))
    if not out_files:
        parser.error(f"No Q2_Gateway-*.out logs found in {args.results_dir}")

    log_rows = [parse_batman_log(p) for p in out_files]
    log_df = pd.DataFrame(log_rows)

    csv_dir = args.results_dir / "csv"
    _, scalars_df, _ = load_scalars(csv_dir / "Q2_Gateway_scalars.csv")
    _, vec_df = load_vectors(csv_dir / "Q2_Gateway_vectors.csv")

    ping_df, timeline_df, ctrl_sizes = analyze_vectors(vec_df)

    # Print representative node[4] routing table (run #0)
    rep = log_rows[0]
    print(f"Parsed {len(out_files)} run(s) of Q2_Gateway\n")
    print(f"=== node[4] routing table at t = {STEADY_TIME:.0f} s (run #0, 3 hops from gw) ===")
    print(format_routing_table(rep["node4_before_host"], rep["node4_before_hna"]))
    print(f"\n=== node[4] routing table at t = {AFTER_TIMEOUT_TIME:.0f} s (run #0, after gw timeout) ===")
    print(format_routing_table(rep["node4_after_host"], rep["node4_after_hna"]))

    print("\n=== Ping summary: node[0] -> lanHost[0] (10 seeds, mean ± 95% CI) ===")
    print(f"  Pings sent (20..100 s)         : {fmt_ci(ping_df['tx_total'], 1)}")
    print(f"  Sent before t=60 s             : {fmt_ci(ping_df['tx_before_60'], 1)}")
    print(f"  Delivered before t=60 s        : {fmt_ci(ping_df['rx_before_60'], 1)}")
    print(f"  Sent at/after t=60 s           : {fmt_ci(ping_df['tx_after_60'], 1)}")
    print(f"  Delivered at/after t=60 s      : {fmt_ci(ping_df['rx_after_60'], 1)}")
    print(f"  Last reply time (s)            : {fmt_ci(ping_df['last_reply_s'], 3)}")
    print(f"  Mean RTT of replies (ms)       : {fmt_ci(ping_df['mean_rtt_ms'], 2)}")

    # Scalar cross-check
    loss_vals = scalars_df[(scalars_df["module"].str.endswith("node[0].app[0]")) &
                           (scalars_df["name"] == "ping loss rate (%)")]["value"]
    if not loss_vals.empty:
        print(f"  Scalar overall loss rate (%)   : {fmt_ci(loss_vals, 2)}")

    print("\n=== HNA lifecycle timings (10 seeds, mean ± 95% CI) ===")
    for label, col in [
        ("node[4] HNA installed (s)", "node4_hna_installed_s"),
        ("node[0] HNA installed (s)", "node0_hna_installed_s"),
        ("node[4] gw timeout (s)", "node4_gw_timeout_s"),
        ("node[4] HNA removed (s)", "node4_hna_removed_s"),
        ("node[0] gw timeout (s)", "node0_gw_timeout_s"),
        ("node[0] HNA removed (s)", "node0_hna_removed_s"),
    ]:
        print(f"  {label:<30}: {fmt_ci(log_df[col], 2)}")

    # Check route counts across all 10 seeds
    before_host_cnt = pd.Series([len(r["node4_before_host"]) for r in log_rows])
    before_hna_cnt = pd.Series([len(r["node4_before_hna"]) for r in log_rows])
    after_host_cnt = pd.Series([len(r["node4_after_host"]) for r in log_rows])
    after_hna_cnt = pd.Series([len(r["node4_after_hna"]) for r in log_rows])
    print("\n=== node[4] route counts (10 seeds) ===")
    print(f"  Before shutdown (t={STEADY_TIME:.0f}s): /32={before_host_cnt.min()}..{before_host_cnt.max()}, HNA={before_hna_cnt.min()}..{before_hna_cnt.max()}")
    print(f"  After timeout   (t={AFTER_TIMEOUT_TIME:.0f}s): /32={after_host_cnt.min()}..{after_host_cnt.max()}, HNA={after_hna_cnt.min()}..{after_hna_cnt.max()}")

    print("\n=== Control packet sizes (payload + 8B UDP + 20B IPv4, summed over 10 seeds) ===")
    print(f"  gw.batman    : {dict(sorted(ctrl_sizes['gw'].items()))}")
    print(f"  node[*].batm : {dict(sorted(ctrl_sizes['mesh'].items()))}")

    # Plot
    mean_timeout = float(pd.to_numeric(log_df["node0_hna_removed_s"], errors="coerce").mean())
    pdf_p, png_p = plot_ping_timeline(timeline_df, mean_timeout, args.out_base)
    print(f"\nGenerated figure: {pdf_p} & {png_p}")


if __name__ == "__main__":
    main()
