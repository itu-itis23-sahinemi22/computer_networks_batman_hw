#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage: scripts/package.sh --report <report.pdf> [-o <OutDir>]
       scripts/package.sh --draft [-o <OutDir>]

Build BLG422E_HW_47.zip from the committed files, one run per configuration and the report.

Options:
  --report <pdf>  Report to include
  --draft         Only warn about missing runs, a missing report or uncommitted changes
  -o <OutDir>     Output directory (default: out)
USAGE
}

NAME="BLG422E_HW_47"
OUT_DIR="out"
REPORT=""
DRAFT=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --report) REPORT="${2:?Missing value for $1}"; shift 2 ;;
        --draft) DRAFT=1; shift ;;
        -o) OUT_DIR="${2:?Missing value for $1}"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Error: Unknown argument '$1'" >&2; usage >&2; exit 1 ;;
    esac
done

# One representative run per configuration (Q3 comparisons: one per protocol)
RUNS=(
    "Q1_Chain-ogmInterval=1-#0"
    "Q1_Diamond-#0"
    "Q1_Grid-ogmInterval=1,windowSize=64-#0"
    "Q2_Gateway-#0"
    "Q2_Asymmetric-asym=false-#0"
    "Q2_Asymmetric-asym=true-#0"
    "Q3_OgmInterval-ogmInterval=1-#0"
    "Q3_OgmSpeed-maxSpeed=10,ogmInterval=1-#0"
)
for r in "batman#_hw.batman.BatmanRouter" "inet.node.aodv.AodvRouter" "inet.node.dsdv.DsdvRouter"; do
    RUNS+=(
        "Q3_Density-numHosts=30,router=$r-#0"
        "Q3_Mobility-maxSpeed=5,router=$r-#0"
        "Q3_FailureBaseline-router=$r-#9"
        "Q3_Failure-router=$r,relay=14-#9"
    )
done

problems=0
problem() { echo "Problem: $1" >&2; problems=$((problems + 1)); }

[[ "$REPORT" = "" || "$REPORT" = /* ]] || REPORT="$PWD/$REPORT"
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

# only committed files, so no build outputs; report/notes are working notes
[[ -z "$(git status --porcelain)" ]] || problem "uncommitted changes are not packaged"
mkdir -p "$STAGE/batman_hw"
git archive HEAD -- . ':(exclude)report/notes' | tar -x -C "$STAGE/batman_hw"

mkdir -p "$STAGE/batman_hw/simulations/results"
for run in "${RUNS[@]}"; do
    for ext in sca vec; do
        if [[ -s "simulations/results/$run.$ext" ]]; then
            cp "simulations/results/$run.$ext" "$STAGE/batman_hw/simulations/results/"
        else
            problem "missing run $run.$ext"
        fi
    done
done

if [[ -f "$REPORT" ]]; then
    cp "$REPORT" "$STAGE/batman_hw/report/$NAME.pdf"
else
    problem "no report PDF"
fi

if [[ "$problems" -gt 0 && "$DRAFT" -eq 0 ]]; then
    echo "Not packaged: $problems problem(s). Use --draft to build anyway." >&2
    exit 1
fi

rm -f "$OUT_DIR/$NAME.zip"
(cd "$STAGE" && zip -qr "$OUT_DIR/$NAME.zip" batman_hw)
ls -lh "$OUT_DIR/$NAME.zip"
