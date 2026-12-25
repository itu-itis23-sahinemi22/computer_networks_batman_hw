#!/usr/bin/env python3
"""Q2.2: TQ values and route of the node[0] <-> node[1] link from Q2_Asymmetric logs.

The logs come from:
  scripts/run.sh -c Q2_Asymmetric -- --cmdenv-express-mode=false --cmdenv-redirect-output=true \\
      '--**.batman.cmdenv-log-level=detail' '--**.cmdenv-log-level=off'
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

from stats_utils import ci95_half_width

SETTLED = 65.0     # s, the 64-entry window is full
FLOW_START = 20.0  # s
SIM_END = 100.0    # s
NODES = {"10.0.0.1": "node[0]", "10.0.0.2": "node[1]", "10.0.0.3": "node[2]"}

EVENT = re.compile(r"\*\* Event #\d+\s+t=(\S+).*? in Q2_Asymmetric\.(node\[\d\])\.batman")
LOCAL = re.compile(r"TQ_local to (\S+): rq=(\d+) eq=(\d+) tq=(\d+)")
PATH = re.compile(r"TQ to (\S+) via (\S+): .* avg=(\d+)")
ROUTE = re.compile(r"Route to (\S+) (?:added via|changed to) ([\d.]+)")


def parse_log(path: Path) -> dict:
    """Return mean TQ values after SETTLED and the next-hop share after FLOW_START."""
    samples: dict = {}
    share = {name: 0.0 for name in NODES.values()}
    t, node, hop, since = 0.0, "", None, FLOW_START
    for line in path.open(errors="replace"):
        if m := EVENT.search(line):
            t, node = float(m[1]), m[2]
        elif (m := LOCAL.search(line)) and t >= SETTLED:
            link = f"{node}->{NODES[m[1]]}"
            for key, value in zip(("rq", "eq", "tq_local"), m.groups()[1:]):
                samples.setdefault(f"{link} {key}", []).append(int(value))
        elif (m := PATH.search(line)) and t >= SETTLED and node == "node[0]" and NODES[m[1]] == "node[1]":
            samples.setdefault(f"node[0]->node[1] avg_tq via {NODES[m[2]]}", []).append(int(m[3]))
        elif (m := ROUTE.search(line)) and node == "node[0]" and NODES[m[1]] == "node[1]":
            if hop and t > since:
                share[hop] += t - since
            hop, since = NODES[m[2]], max(t, FLOW_START)
    if hop:
        share[hop] += SIM_END - since
    row = {key: sum(v) / len(v) for key, v in samples.items()}
    row["route direct (% of time)"] = 100 * share["node[1]"] / (SIM_END - FLOW_START)
    row["route via node[2] (% of time)"] = 100 * share["node[2]"] / (SIM_END - FLOW_START)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", nargs="?", type=Path,
                        default=Path(__file__).resolve().parent.parent / "simulations" / "results")
    args = parser.parse_args()

    rows = []
    for path in sorted(args.results.glob("Q2_Asymmetric-*.out")):
        rows.append({"penalty": "on" if "asym=true" in path.name else "off", **parse_log(path)})
    if not rows:
        parser.error(f"no Q2_Asymmetric-*.out logs in {args.results}")

    runs = pd.DataFrame(rows)
    table = pd.DataFrame({
        penalty: {c: f"{g[c].mean():.1f} ± {ci95_half_width(g[c]):.1f}" for c in runs.columns if c != "penalty"}
        for penalty, g in runs.groupby("penalty")
    })
    print(f"Runs: {runs['penalty'].value_counts().to_dict()}, mean ± 95% CI, TQ sampled for t >= {SETTLED:.0f} s")
    print(table.to_string())


if __name__ == "__main__":
    main()
