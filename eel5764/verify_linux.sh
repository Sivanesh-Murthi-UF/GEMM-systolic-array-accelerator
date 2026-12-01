#!/usr/bin/env bash
# GEMM-systolic-array-accelerator
# Evaluating Systolic-Array Scaling Under Memory-System Constraints
#
# Authors: Swetha Gendlur Nagarajan and Sivanesh Murthi
# University of Florida | EEL 5764 Computer Architecture | Fall 2026
#
# This project studies how array size and memory-system behavior affect
# signed integer matrix multiplication (GEMM). It includes a scalar CPU
# baseline and analytical model, a CPU-controlled gem5 accelerator, and
# a Verilog implementation with self-checking tests and a MAX 10 FPGA
# self-test design.

set -euo pipefail

ROOT="$HOME/systolic_array_project/eel5764"
BUILD="$ROOT/build"
OUTPUTS="$ROOT/Results"
HOST_CXX="${HOST_CXX:-g++}"

cd "$ROOT"

echo "Project directory:    $ROOT"
echo "Host executable:      $BUILD/gemm_host"
echo "Analytical results:   $OUTPUTS"
echo "Analytical plots:     $OUTPUTS/plots"

command -v "$HOST_CXX" >/dev/null || {
    echo "Missing host compiler: $HOST_CXX" >&2
    exit 1
}

python3 -c "import matplotlib" || {
    echo "Install plotting dependency: python3 -m pip install matplotlib" >&2
    exit 1
}

bash -n "$ROOT/run.sh"
bash -n "$ROOT/verify_linux.sh"

python3 "$ROOT/verify.py"

mkdir -p "$BUILD" "$OUTPUTS"

"$HOST_CXX" \
    -O2 \
    -std=c++17 \
    -fno-tree-vectorize \
    "$ROOT/gemm.cpp" \
    -o "$BUILD/gemm_host"

for n in 64 128 256; do
    echo "Checking host GEMM: N=$n"
    "$BUILD/gemm_host" "$n"
done

python3 "$ROOT/analysis.py" \
    --model-only \
    --results "$OUTPUTS"

python3 "$ROOT/plot.py" \
    --results "$OUTPUTS"

echo "Verification completed successfully."