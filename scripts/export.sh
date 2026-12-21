#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: scripts/export.sh [-c] <Config> [options]

Options:
  -c <Config>           Configuration name (can also be given as 1st positional arg)
  -o <OutDir>           Output directory (default: simulations/results/csv)
  --glob <Prefix>       File prefix inside simulations/results/ (default: <Config>-*)
  --vectors             Also export filtered .vec files to <Config>_vectors.csv
  --vectors-only        Export only .vec files (skip .sca export)
  -f <Filter>           opp_scavetool filter for vectors (overrides default metric filter)
  --sca-filter <Filter> Optional opp_scavetool filter for scalars/statistics
  -h, --help            Show this help message
EOF
}

CONFIG=""
OUT_DIR=""
GLOB_PREFIX=""
EXPORT_SCALARS=1
EXPORT_VECTORS=0
SCA_FILTER=""
VEC_FILTER='name=~"originatorCount:vector" OR name=~"routeChanged:vector" OR name=~"routeTableChanges:vector" OR name=~"routingControlBytes:vector" OR name=~"packetReceived:vector*" OR name=~"packetSent:vector*" OR name=~"endToEndDelay:vector" OR name=~"rcvdPkLifetime:vector" OR name=~"rtt:vector"'

while [[ $# -gt 0 ]]; do
    case "$1" in
        -c|--config)
            CONFIG="${2:?Missing value for $1}"
            shift 2
            ;;
        -o|--out-dir)
            OUT_DIR="${2:?Missing value for $1}"
            shift 2
            ;;
        --glob)
            GLOB_PREFIX="${2:?Missing value for $1}"
            shift 2
            ;;
        --vectors)
            EXPORT_VECTORS=1
            shift
            ;;
        --vectors-only)
            EXPORT_SCALARS=0
            EXPORT_VECTORS=1
            shift
            ;;
        -f|--vec-filter)
            VEC_FILTER="${2:?Missing value for $1}"
            shift 2
            ;;
        --sca-filter)
            SCA_FILTER="${2:?Missing value for $1}"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        -*)
            echo "Error: Unknown option '$1'" >&2
            usage >&2
            exit 1
            ;;
        *)
            if [[ -z "$CONFIG" ]]; then
                CONFIG="$1"
                shift
            else
                echo "Error: Unexpected positional argument '$1'" >&2
                usage >&2
                exit 1
            fi
            ;;
    esac
done

if [[ -z "$CONFIG" ]]; then
    echo "Error: Configuration name is required." >&2
    usage >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
RESULTS_DIR="$REPO_ROOT/simulations/results"
OUT_DIR="${OUT_DIR:-$RESULTS_DIR/csv}"
GLOB_PREFIX="${GLOB_PREFIX:-${CONFIG}-*}"

mkdir -p "$OUT_DIR"
shopt -s nullglob

if [[ "$EXPORT_SCALARS" -eq 1 ]]; then
    SCA_FILES=("$RESULTS_DIR"/${GLOB_PREFIX}.sca)
    if [[ ${#SCA_FILES[@]} -eq 0 ]]; then
        echo "Error: No .sca files matching '${RESULTS_DIR}/${GLOB_PREFIX}.sca'." >&2
        exit 1
    fi

    SCA_OUT="${OUT_DIR}/${CONFIG}_scalars.csv"
    CMD=(opp_scavetool export -T sth -F CSV-R -o "$SCA_OUT")
    if [[ -n "$SCA_FILTER" ]]; then
        CMD+=(-f "$SCA_FILTER")
    fi
    CMD+=("${SCA_FILES[@]}")

    echo "Exporting ${#SCA_FILES[@]} .sca file(s) -> $SCA_OUT"
    "${CMD[@]}"
    ls -lh "$SCA_OUT"
fi

if [[ "$EXPORT_VECTORS" -eq 1 ]]; then
    VEC_FILES=("$RESULTS_DIR"/${GLOB_PREFIX}.vec)
    if [[ ${#VEC_FILES[@]} -eq 0 ]]; then
        echo "Error: No .vec files matching '${RESULTS_DIR}/${GLOB_PREFIX}.vec'." >&2
        exit 1
    fi

    VEC_OUT="${OUT_DIR}/${CONFIG}_vectors.csv"
    echo "Exporting ${#VEC_FILES[@]} .vec file(s) -> $VEC_OUT"
    echo "Vector filter: $VEC_FILTER"
    opp_scavetool export -T v -f "$VEC_FILTER" -F CSV-R -o "$VEC_OUT" "${VEC_FILES[@]}"
    ls -lh "$VEC_OUT"
fi