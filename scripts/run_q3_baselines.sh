#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: scripts/run_q3_baselines.sh [options]

Execute all 160 Q3 AODV and DSDV baseline simulation runs (Issue #10):
  - Q3_Density:  numHosts in {10, 20, 30, 40} x {AODV, DSDV} x 10 seeds = 80 runs
  - Q3_Mobility: maxSpeed in {2, 5, 10, 20}   x {AODV, DSDV} x 10 seeds = 80 runs
Records per-block wall-clock timings, exports scalars, and generates baseline
diagnostic summaries/figures under simulations/results/.

Options:
  -j, --jobs <N>   Parallel workers for scripts/run.sh (default: min(10, nproc))
  --clean          Remove previous Q3_Density/Q3_Mobility results & CSVs first
  --skip-export    Skip export.sh and analyze_config.py after simulations finish
  --dry-run        Print matched run counts for all 16 blocks without running
  -h, --help       Show this help message
EOF
}

DEFAULT_NPROC="$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4)"
if [[ "$DEFAULT_NPROC" -gt 10 ]]; then
    JOBS=10
else
    JOBS="$DEFAULT_NPROC"
fi

CLEAN=0
SKIP_EXPORT=0
DRY_RUN=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        -j|--jobs)
            JOBS="${2:?Missing value for $1}"
            shift 2
            ;;
        --clean)
            CLEAN=1
            shift
            ;;
        --skip-export)
            SKIP_EXPORT=1
            shift
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Error: Unknown argument '$1'" >&2
            usage >&2
            exit 1
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
RESULTS_DIR="$REPO_ROOT/simulations/results"
CSV_DIR="$RESULTS_DIR/csv"
BASELINE_FIG_DIR="$RESULTS_DIR/baseline_figures"
TIMING_CSV="$CSV_DIR/q3_baseline_timings.csv"

now_sec() {
    python3 -c 'import time; print(f"{time.perf_counter():.3f}")' 2>/dev/null \
        || date +%s.%N 2>/dev/null \
        || date +%s
}

# Exact OMNeT++ 6.4.0 filter syntax (regex =~ "*Aodv*" matches 0 runs on 6.4.0)
ROUTERS=(
    "inet.node.aodv.AodvRouter"
    "inet.node.dsdv.DsdvRouter"
)
NUM_HOSTS_LIST=(10 20 30 40)
MAX_SPEED_LIST=(2 5 10 20)

declare -a BLOCK_CONFIGS=()
declare -a BLOCK_ROUTERS=()
declare -a BLOCK_PNAMES=()
declare -a BLOCK_PVALS=()
declare -a BLOCK_FILTERS=()

for router in "${ROUTERS[@]}"; do
    for nh in "${NUM_HOSTS_LIST[@]}"; do
        BLOCK_CONFIGS+=("Q3_Density")
        BLOCK_ROUTERS+=("$router")
        BLOCK_PNAMES+=("numHosts")
        BLOCK_PVALS+=("$nh")
        BLOCK_FILTERS+=("\$router == \"${router}\" && \$numHosts == ${nh}")
    done
done

for router in "${ROUTERS[@]}"; do
    for spd in "${MAX_SPEED_LIST[@]}"; do
        BLOCK_CONFIGS+=("Q3_Mobility")
        BLOCK_ROUTERS+=("$router")
        BLOCK_PNAMES+=("maxSpeed")
        BLOCK_PVALS+=("$spd")
        BLOCK_FILTERS+=("\$router == \"${router}\" && \$maxSpeed == ${spd}")
    done
done

if [[ "$DRY_RUN" -eq 1 ]]; then
    TOTAL_SELECTED=0
    echo "============================================================"
    echo "Dry-run: Q3 AODV/DSDV Baseline Sweep (${#BLOCK_CONFIGS[@]} blocks)"
    echo "============================================================"
    for i in "${!BLOCK_CONFIGS[@]}"; do
        cfg="${BLOCK_CONFIGS[$i]}"
        rtr="${BLOCK_ROUTERS[$i]}"
        pname="${BLOCK_PNAMES[$i]}"
        pval="${BLOCK_PVALS[$i]}"
        flt="${BLOCK_FILTERS[$i]}"
        OUT="$("$SCRIPT_DIR/run.sh" -c "$cfg" -r "$flt" --dry-run 2>&1)"
        COUNT="$(echo "$OUT" | awk '/^Number of runs selected:/ { print $5 }')"
        COUNT="${COUNT:-0}"
        TOTAL_SELECTED=$((TOTAL_SELECTED + COUNT))
        printf "  [%02d/%02d] %-12s %-26s %s=%-3s -> %s run(s)\n" \
            "$((i + 1))" "${#BLOCK_CONFIGS[@]}" "$cfg" "$rtr" "$pname" "$pval" "$COUNT"
    done
    echo "------------------------------------------------------------"
    echo "Total matched runs: ${TOTAL_SELECTED}"
    echo "============================================================"
    exit 0
fi

mkdir -p "$RESULTS_DIR" "$CSV_DIR"

if [[ "$CLEAN" -eq 1 ]]; then
    echo "Cleaning previous Q3_Density / Q3_Mobility results and CSV exports..."
    rm -f "$RESULTS_DIR"/Q3_Density-* "$RESULTS_DIR"/Q3_Mobility-*
    rm -f "$CSV_DIR"/Q3_Density_* "$CSV_DIR"/Q3_Mobility_* "$TIMING_CSV"
fi

echo "config,router,param_name,param_value,runs,jobs,wall_elapsed_s,amortized_s_per_run" > "$TIMING_CSV"

SWEEP_START="$(now_sec)"
TOTAL_RUNS=0

echo "============================================================"
echo "Starting Q3 AODV/DSDV Baseline Sweep"
echo "Blocks  : ${#BLOCK_CONFIGS[@]} (16 x 10 seeds = 160 runs)"
echo "Workers : -j${JOBS}"
echo "Timings : ${TIMING_CSV}"
echo "============================================================"

for i in "${!BLOCK_CONFIGS[@]}"; do
    cfg="${BLOCK_CONFIGS[$i]}"
    rtr="${BLOCK_ROUTERS[$i]}"
    pname="${BLOCK_PNAMES[$i]}"
    pval="${BLOCK_PVALS[$i]}"
    flt="${BLOCK_FILTERS[$i]}"

    echo ""
    printf "[%02d/%02d] Running %s | %s | %s=%s\n" \
        "$((i + 1))" "${#BLOCK_CONFIGS[@]}" "$cfg" "$rtr" "$pname" "$pval"

    BLOCK_START="$(now_sec)"
    "$SCRIPT_DIR/run.sh" -c "$cfg" -r "$flt" -j "$JOBS"
    BLOCK_END="$(now_sec)"

    RUNS_IN_BLOCK=10
    ELAPSED="$(python3 -c "print(f'{float(${BLOCK_END}) - float(${BLOCK_START}):.3f}')")"
    AMORTIZED="$(python3 -c "print(f'{(float(${BLOCK_END}) - float(${BLOCK_START})) / ${RUNS_IN_BLOCK}:.3f}')")"
    TOTAL_RUNS=$((TOTAL_RUNS + RUNS_IN_BLOCK))

    echo "${cfg},${rtr},${pname},${pval},${RUNS_IN_BLOCK},${JOBS},${ELAPSED},${AMORTIZED}" >> "$TIMING_CSV"
    printf "  -> Block elapsed: %ss (amortized %ss/run)\n" "$ELAPSED" "$AMORTIZED"
done

SWEEP_END="$(now_sec)"
SWEEP_ELAPSED="$(python3 -c "print(f'{float(${SWEEP_END}) - float(${SWEEP_START}):.3f}')")"

echo ""
echo "============================================================"
echo "Sweep Timing Summary (jobs=${JOBS})"
echo "============================================================"
python3 - "$TIMING_CSV" "$SWEEP_ELAPSED" "$TOTAL_RUNS" <<'PYEOF'
import csv
import sys
from collections import defaultdict

timing_csv, total_wall, total_runs = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
by_cfg_proto = defaultdict(lambda: [0, 0.0])
by_proto = defaultdict(lambda: [0, 0.0])

with open(timing_csv, newline="") as f:
    for row in csv.DictReader(f):
        cfg = row["config"]
        rtr = row["router"].split(".")[-1]
        runs = int(row["runs"])
        el = float(row["wall_elapsed_s"])
        by_cfg_proto[(cfg, rtr)][0] += runs
        by_cfg_proto[(cfg, rtr)][1] += el
        by_proto[rtr][0] += runs
        by_proto[rtr][1] += el

for (cfg, rtr), (runs, el) in sorted(by_cfg_proto.items()):
    print(f"  {cfg:12s} {rtr:12s}: {runs:3d} runs in {el:8.2f}s (avg {el / runs:.2f}s/run)")
print("  ---")
for rtr, (runs, el) in sorted(by_proto.items()):
    print(f"  TOTAL        {rtr:12s}: {runs:3d} runs in {el:8.2f}s (avg {el / runs:.2f}s/run)")
print("  ---")
print(f"  ALL RUNS                 : {total_runs:3d} runs in {total_wall:8.2f}s (avg {total_wall / total_runs:.2f}s/run)")
PYEOF
echo "============================================================"

if [[ "$SKIP_EXPORT" -eq 1 ]]; then
    echo "Skipping export and analysis (--skip-export)."
    exit 0
fi

# Remove stale vector CSVs from Issue #9 tests so analyze_config.py does not auto-load them
rm -f "$CSV_DIR/Q3_Density_vectors.csv" "$CSV_DIR/Q3_Mobility_vectors.csv"

echo ""
echo "Exporting scalars..."
"$SCRIPT_DIR/export.sh" Q3_Density
"$SCRIPT_DIR/export.sh" Q3_Mobility

echo ""
echo "Computing metrics, 95% CI summaries, and baseline diagnostic plots..."
mkdir -p "$BASELINE_FIG_DIR"
python3 "$SCRIPT_DIR/analyze_config.py" -c Q3_Density --out-dir "$BASELINE_FIG_DIR" --prefix baseline_
python3 "$SCRIPT_DIR/analyze_config.py" -c Q3_Mobility --out-dir "$BASELINE_FIG_DIR" --prefix baseline_

echo ""
echo "Done. Results in: $RESULTS_DIR"
echo "CSVs in         : $CSV_DIR"
echo "Baseline plots  : $BASELINE_FIG_DIR"
