#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONNOUSERSITE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 SC2_STARTUP_TIMEOUT=240
export SC2PATH="${SC2PATH:-$HOME/StarCraftII}"
export TMPDIR="$PWD/.tmp"
mkdir -p "$TMPDIR"
py="${K2D_PY:-python3}"
exec "$py" -B -u run_vs_ai.py "$@"
