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
GEM5_ROOT="/mnt/gem5disk/gem5-files/gem5"
GEM5_BIN="$GEM5_ROOT/build/RISCV/gem5.opt"

CXX="${CXX:-riscv64-linux-gnu-g++}"
BUILD="$ROOT/build"
BINARY="$BUILD/gemm_riscv"
CONFIG="$ROOT/configs/gemm_se.py"
M5_ASM="$GEM5_ROOT/util/m5/src/abi/riscv/m5op.S"

# Override OUT when repeating the experiment.
OUT="${OUT:-$ROOT/results}"

cd "$ROOT"

command -v "$CXX" >/dev/null || {
    echo "Missing RISC-V compiler: $CXX" >&2
    exit 1
}

test -x "$GEM5_BIN" || {
    echo "Missing gem5 executable: $GEM5_BIN" >&2
    exit 1
}

for file in "$ROOT/gemm.cpp" "$CONFIG" "$M5_ASM"; do
    test -f "$file" || {
        echo "Missing required file: $file" >&2
        exit 1
    }
done

python3 -c "import matplotlib" || {
    echo "Install plotting dependency: python3 -m pip install matplotlib" >&2
    exit 1
}

mkdir -p "$BUILD" "$OUT"

# Convert the output directory to an absolute path.
OUT="$(cd -- "$OUT" && pwd -P)"

echo "Project directory:  $ROOT"
echo "gem5 executable:    $GEM5_BIN"
echo "RISC-V executable:  $BINARY"
echo "Simulation results: $OUT"

# Check all destinations before starting any simulation.
for cache in low nominal high; do
    for n in 64 128 256; do
        dir="$OUT/${cache}_N${n}"

        if [[ -e "$dir" ]]; then
            echo "Existing simulation directory: $dir" >&2
            echo "Choose a fresh output directory using OUT." >&2
            exit 1
        fi
    done
done

echo "Compiling RISC-V GEMM..."

"$CXX" \
    -O2 \
    -std=c++17 \
    -static \
    -march=rv64gc \
    -mabi=lp64d \
    -fno-tree-vectorize \
    -fno-unroll-loops \
    -DGEM5 \
    -I"$GEM5_ROOT/include" \
    "$ROOT/gemm.cpp" \
    "$M5_ASM" \
    -o "$BINARY"

"$CXX" --version > "$OUT/compiler-version.txt"

for cache in low nominal high; do
    for n in 64 128 256; do
        dir="$OUT/${cache}_N${n}"
        mkdir -p "$dir"

        echo "Running cache=$cache N=$n"
        echo "Log: $dir/run.log"

        if ! "$GEM5_BIN" \
            --outdir="$dir" \
            "$CONFIG" \
            --binary "$BINARY" \
            --n "$n" \
            --cache "$cache" \
            > "$dir/run.log" 2>&1; then
            echo "Simulation failed. Last log lines:" >&2
            tail -n 40 "$dir/run.log" >&2
            exit 1
        fi

        if ! grep -q "VERIFY PASS N=$n " "$dir/run.log"; then
            echo "Benchmark verification missing: $dir/run.log" >&2
            exit 1
        fi

        test -f "$dir/roi.json" || {
            echo "Missing successful ROI metadata: $dir/roi.json" >&2
            exit 1
        }

        echo "Completed cache=$cache N=$n"
    done
done

python3 "$ROOT/analysis.py" --results "$OUT"
python3 "$ROOT/plot.py" --results "$OUT"

echo "All nine simulations completed successfully."
echo "CSV files: $OUT"
echo "Plots:     $OUT/plots"