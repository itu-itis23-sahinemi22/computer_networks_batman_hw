#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: scripts/pipeline.sh -c <Config> [options]

One-command pipeline: run simulations -> export CSV -> compute 95% CI & plots.

Options:
  -c <Config>       OMNeT++ configuration name (required)
  -r <Filter>       Run filter passed to scripts/run.sh
  -j <Jobs>         Parallel workers passed to scripts/run.sh
  --skip-run        Skip simulation execution (reuse existing .sca/.vec files)
  --vectors         Also export filtered .vec files via scripts/export.sh
  --metrics <List>  Comma-separated metrics passed to analyze_config.py
  --prefix <Str>    Optional filename prefix for figures (e.g. test_)
  --out-dir <Dir>   Override figure output directory (default: report/figures)
  -h, --help        Show this help message
EOF
}

CONFIG=""
RUN_FILTER=""
JOBS=""
SKIP_RUN=0
EXPORT_VECTORS=0
METRICS=""
PREFIX=""
OUT_DIR=""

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
        --skip-run)
            SKIP_RUN=1
            shift
            ;;
        --vectors)
            EXPORT_VECTORS=1
            shift
            ;;
        --metrics)
            METRICS="${2:?Missing value for $1}"
            shift 2
            ;;
        --prefix)
            PREFIX="${2:?Missing value for $1}"
            shift 2
            ;;
        --out-dir)
            OUT_DIR="${2:?Missing value for $1}"
            shift 2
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

if [[ -z "$CONFIG" ]]; then
    echo "Error: -c <Config> is required." >&2
    usage >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "$SKIP_RUN" -eq 0 ]]; then
    RUN_CMD=("$SCRIPT_DIR/run.sh" -c "$CONFIG")
    [[ -n "$RUN_FILTER" ]] && RUN_CMD+=(-r "$RUN_FILTER")
    [[ -n "$JOBS" ]] && RUN_CMD+=(-j "$JOBS")
    "${RUN_CMD[@]}"
fi

EXPORT_CMD=("$SCRIPT_DIR/export.sh" "$CONFIG")
[[ "$EXPORT_VECTORS" -eq 1 ]] && EXPORT_CMD+=(--vectors)
"${EXPORT_CMD[@]}"

ANALYZE_CMD=(python3 "$SCRIPT_DIR/analyze_config.py" -c "$CONFIG")
[[ -n "$METRICS" ]] && ANALYZE_CMD+=(--metrics "$METRICS")
[[ -n "$PREFIX" ]] && ANALYZE_CMD+=(--prefix "$PREFIX")
[[ -n "$OUT_DIR" ]] && ANALYZE_CMD+=(--out-dir "$OUT_DIR")
"${ANALYZE_CMD[@]}"