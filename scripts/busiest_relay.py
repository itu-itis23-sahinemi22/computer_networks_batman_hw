#!/usr/bin/env python3
"""Q3_Failure: busiest relay per seed, from the runs without the failure.

  scripts/run.sh -c Q3_FailureBaseline
  scripts/export.sh Q3_FailureBaseline
  python3 scripts/busiest_relay.py

numForwarded also counts a node's own unicast packets, and an end point cannot recover its
own flow, so the flow end points host[0..9] are excluded. Counts are summed over the three
protocols: every protocol loses the same node for the same seed.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from scave_loader import load_scalars

END_POINTS = 10


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scalars", type=Path, default=root / "simulations/results/csv/Q3_FailureBaseline_scalars.csv")
    parser.add_argument("--out", type=Path, default=root / "report/figures/Q3_Failure_relays.csv")
    args = parser.parse_args()

    meta, scalars, _ = load_scalars(args.scalars)
    fwd = scalars[scalars["name"] == "numForwarded"].merge(meta[["run", "router", "repetition"]], on="run")
    fwd["host"] = fwd["module"].str.extract(r"host\[(\d+)\]", expand=False).astype(int)
    fwd = fwd[fwd["host"] >= END_POINTS]

    counts = fwd.pivot_table(index=["repetition", "host"], columns="router", values="value", aggfunc="sum")
    counts["total"] = counts.sum(axis=1)
    relays = counts.loc[counts.groupby("repetition")["total"].idxmax()].astype(int).reset_index()

    relays.to_csv(args.out, index=False)
    print(relays.to_string(index=False))
    print("relay =", ", ".join(relays["host"].astype(str)), "! repetition")


if __name__ == "__main__":
    main()
