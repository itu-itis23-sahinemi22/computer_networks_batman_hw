#!/usr/bin/env python3
"""Q1.5: chosen A -> D path and TQ values from Q1_Diamond logs.

The logs come from:
  scripts/run.sh -c Q1_Diamond -- --cmdenv-express-mode=false --cmdenv-redirect-output=true \\
      '--**.batman.cmdenv-log-level=detail' '--**.cmdenv-log-level=off'
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

from q2_asymmetric import LOCAL, PATH, ROUTE
from stats_utils import ci95_half_width

SETTLED = 65.0     # s, the 64-entry window is full
FLOW_START = 20.0  # s
SIM_END = 100.0    # s
NODES = {"10.0.0.1": "A", "10.0.0.2": "B", "10.0.0.3": "C1", "10.0.0.4": "C2", "10.0.0.5": "D"}
LINKS = ["A->B", "B->D", "B->C2", "A->C1", "C1->C2", "C2->D"]

EVENT = re.compile(r"\*\* Event #\d+\s+t=(\S+).*? in Q1_Diamond\.(\w+)\.batman")


def current_path(hop: dict) -> str:
    path = ["A"]
    while path[-1] != "D":
        nxt = hop.get(path[-1])
        if nxt is None or nxt in path:
            return "no path / loop"
        path.append(nxt)
    return "-".join(path)


def parse_log(path: Path) -> dict:
    """Return mean TQ values after SETTLED and the share of each A -> D path after FLOW_START."""
    samples: dict = {}
    share: dict = {}
    hop: dict = {}  # node -> next hop toward D
    t, node, since = 0.0, "", FLOW_START
    for line in path.open(errors="replace"):
        if m := EVENT.search(line):
            t, node = float(m[1]), m[2]
        elif (m := LOCAL.search(line)) and t >= SETTLED:
            link = f"{node}->{NODES[m[1]]}"
            if link in LINKS:
                samples.setdefault(f"tq_local {link}", []).append(int(m[4]))
        elif (m := PATH.search(line)) and t >= SETTLED and node in ("A", "B") and NODES[m[1]] == "D":
            samples.setdefault(f"average_tq {node}->D via {NODES[m[2]]}", []).append(int(m[3]))
        elif (m := ROUTE.search(line)) and NODES[m[1]] == "D":
            if t > since:
                p = current_path(hop)
                share[p] = share.get(p, 0.0) + t - since
                since = t
            hop[node] = NODES[m[2]]
    p = current_path(hop)
    share[p] = share.get(p, 0.0) + SIM_END - since
    row = {key: sum(v) / len(v) for key, v in samples.items()}
    row.update({f"path {p} (% of time)": 100 * s / (SIM_END - FLOW_START) for p, s in share.items()})
    return row


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", nargs="?", type=Path, default=root / "simulations" / "results")
    parser.add_argument("--out", type=Path, default=root / "report" / "figures" / "Q1_Diamond_tq_paths.csv")
    args = parser.parse_args()

    logs = sorted(args.results.glob("Q1_Diamond-*.out"))
    if not logs:
        parser.error(f"no Q1_Diamond-*.out logs in {args.results}")
    runs = pd.DataFrame([parse_log(p) for p in logs])
    path_cols = [c for c in runs.columns if c.startswith("path ")]
    runs[path_cols] = runs[path_cols].fillna(0.0)

    table = pd.DataFrame({"mean": runs.mean(), "ci95": runs.apply(ci95_half_width), "runs": runs.count()}).sort_index()
    table.to_csv(args.out, index_label="metric", float_format="%.2f")
    print(f"{len(logs)} runs, TQ sampled for t >= {SETTLED:.0f} s, paths for t >= {FLOW_START:.0f} s")
    print(table.round(1).to_string())
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
