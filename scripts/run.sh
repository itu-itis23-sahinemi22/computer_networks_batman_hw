#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: scripts/run.sh -c <Config> [options] [-- <extra opp_run args>]

Options:
  -c <Config>     OMNeT++ configuration name (required, e.g. Q3_Density)
  -r <Filter>     Run filter or run numbers passed to opp_run -r
  -j <Jobs>       Parallel workers for opp_runall (default: CPU count)
  -b <Batch>      Runs per worker batch for opp_runall (default: 1)
  --dry-run       List matched runs (-q runs) without executing simulations
  -h, --help      Show this help message

Environment overrides:
  INET_REL        Path to INET relative to simulations/ (default: auto-detect ../../inet-4.7.0 or ../../inet)
  INET_ROOT       Absolute path to INET (used if INET_REL is unset)
EOF
}

CONFIG=""
RUN_FILTER=""
JOBS="$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4)"
BATCH=1
DRY_RUN=0
EXTRA_ARGS=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        -c|--config)
            CONFIG="${2:?Missing value for $1}"
            shift 2
            ;;
        -r|--run-filter)
            RUN_FILTER="${2:?Missing value for $1}"
            shift 2
            ;;
        -j|--jobs)
            JOBS="${2:?Missing value for $1}"
            shift 2
            ;;
        -b|--batch)
            BATCH="${2:?Missing value for $1}"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        --)
            shift
            EXTRA_ARGS+=("$@")
            break
            ;;
        *)
            echo "Error: Unknown argument '$1'" >&2
            usage >&2
            exit 1
            ;;
    esac
done

if [[ -z "$CONFIG" ]]; then
    echo "Error: -c <Config> is required." >&2
    usage >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SIM_DIR="$REPO_ROOT/simulations"

cd "$SIM_DIR"

# Resolve INET relative to simulations/ so Windows -n paths never contain drive colons (C:/...)
if [[ -z "${INET_REL:-}" ]]; then
    if [[ -d "../../inet-4.7.0/src" ]]; then
        INET_REL="../../inet-4.7.0"
    elif [[ -d "../../inet/src" ]]; then
        INET_REL="../../inet"
    elif [[ -n "${INET_ROOT:-}" && -d "${INET_ROOT}/src" ]]; then
        INET_REL="$(realpath --relative-to="$SIM_DIR" "$INET_ROOT")"
    else
        echo "Error: Could not find INET directory. Set INET_REL (relative to simulations/) or INET_ROOT." >&2
        exit 1
    fi
fi

if [[ ! -d "${INET_REL}/src/inet" ]]; then
    echo "Error: Expected INET sources at '${SIM_DIR}/${INET_REL}/src/inet'." >&2
    exit 1
fi

# Verify batman_hw release library exists
if [[ ! -f "../src/libbatman_hw.dll" && ! -f "../src/libbatman_hw.so" && ! -f "../src/libbatman_hw.dylib" ]]; then
    echo "Error: Release library ../src/libbatman_hw.{dll,so,dylib} not found. Build in release mode first." >&2
    exit 1
fi

# Put libINET.dll / libINET.so on library search paths automatically
INET_SRC_ABS="$(cd "${INET_REL}/src" && pwd)"
export PATH="${INET_SRC_ABS}:${PATH}"
export LD_LIBRARY_PATH="${INET_SRC_ABS}:${LD_LIBRARY_PATH:-}"

OPP_ARGS=(
    -u Cmdenv
    -l ../src/batman_hw
    -l "${INET_REL}/src/INET"
    -n ".:../src:${INET_REL}/src/inet"
    -c "$CONFIG"
)

if [[ -n "$RUN_FILTER" ]]; then
    OPP_ARGS+=(-r "$RUN_FILTER")
fi

if [[ ${#EXTRA_ARGS[@]} -gt 0 ]]; then
    OPP_ARGS+=("${EXTRA_ARGS[@]}")
fi

if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[dry-run] Config=$CONFIG Filter=${RUN_FILTER:-<all>} INET_REL=$INET_REL"
    exec opp_run "${OPP_ARGS[@]}" -q runs
fi

# Count matched runs before launching
RUN_COUNT="$(
    opp_run "${OPP_ARGS[@]}" -q runnumbers 2>/dev/null \
    | awk '/^Run numbers:/ { print NF - 2; found=1 } END { if (!found) print 0 }'
)"

echo "============================================================"
echo "Config     : $CONFIG"
echo "Run filter : ${RUN_FILTER:-<all>}"
echo "Runs       : ${RUN_COUNT}"
echo "Workers    : -j${JOBS} (batch=${BATCH})"
echo "INET path  : ${INET_REL}"
echo "============================================================"

if [[ "$RUN_COUNT" -eq 0 ]]; then
    echo "Error: 0 runs matched config '$CONFIG' with filter '${RUN_FILTER:-<all>}'." >&2
    exit 1
fi

START_TS="$(date +%s)"
opp_runall -j"$JOBS" -b"$BATCH" opp_run "${OPP_ARGS[@]}"
END_TS="$(date +%s)"

ELAPSED="$((END_TS - START_TS))"
AVG_SEC="$(awk -v e="$ELAPSED" -v n="$RUN_COUNT" 'BEGIN { if (n > 0) printf "%.2f", e / n; else print "N/A" }')"

echo "============================================================"
echo "Finished $RUN_COUNT run(s) for $CONFIG in ${ELAPSED}s (avg ${AVG_SEC}s/run wall-clock)"
echo "============================================================"