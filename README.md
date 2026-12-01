<p align="center">
  <img src="docs/figures/banner.png" alt="GEMM - Evaluation and Implementation of a Systolic-Array Accelerator under Memory Constraints" width="100%">
</p>

<p align="center">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-0795A3">
  <img alt="Simulator: gem5" src="https://img.shields.io/badge/simulator-gem5-C66B24">
  <img alt="ISA: RISC-V" src="https://img.shields.io/badge/ISA-RISC--V-13212A">
  <img alt="RTL: Verilog" src="https://img.shields.io/badge/RTL-Verilog-07565F">
  <img alt="FPGA: MAX 10" src="https://img.shields.io/badge/FPGA-MAX%2010-5A6B76">
</p>

A larger systolic array performs more multiply-accumulates (MACs) per clock, but it only helps if memory can deliver operands fast enough. This project measures that **compute-versus-memory balance** for signed 32-bit integer matrix multiplication (GEMM, C = A × B) at N = 64, 128 and 256, using 4×4, 8×8 and 16×16 output-stationary arrays.

The work is built in three stages:

| Stage | Folder | What it contains |
|---|---|---|
| 1. CPU baseline and analytical model | [`eel5764/`](eel5764) | Scalar GEMM on a RISC-V CPU in gem5, plus a Python model of array cycles, utilization and bandwidth demand |
| 2. gem5 accelerator | [`eel5764-cpu-accel/`](eel5764-cpu-accel) | `EelSystolic`, a custom gem5 device driven by a RISC-V program through memory-mapped registers, with a 63-run verified sweep |
| 3. Verilog RTL and FPGA | [`eel5764-rtl/`](eel5764-rtl) | Six synthesizable modules with the same register map and tile schedule, self-checking testbenches, and a MAX 10 self-test build |

> **All speedups are gem5 simulation results** compared against a matched scalar CPU baseline. 
## Key results

| Result | What it means |
|---|---|
| **291.72×** | Peak simulated speedup (N = 128, 16×16 array, 64-byte requests, nominal caches) |
| **93.15–99.44%** | Share of active accelerator cycles spent on memory/controller service, across all 54 accelerator runs |
| **2.08–3.66×** | Latency improvement per doubling of the array dimension (4× the PEs), below the 3.3–3.9× that compute alone predicts |
| **81.01% vs 1.95%** | PE utilization during compute vs over the whole timed region, in the peak run |
| **12 / 12** | Re-simulated RTL configurations whose compute cycles match the closed-form model and gem5 |

**Main finding.** Every tested configuration spends most of its time waiting for serialized memory requests, yet larger arrays keep reducing latency through 16×16. Bigger output tiles cut total operand traffic (read bytes scale as 8N³/P), so a larger array reduces both compute time and the number of memory round trips. The expected saturation knee did not appear in the tested range.

## Architecture

<p align="center">
  <img src="docs/figures/architecture.png" alt="Simulated system: CPU, L1 data cache, coherent L2 bus, L2, memory bus and DDR3 on the left; accelerator device with systolic array, data port and control registers on the right, connected through a one-line DMA cache" width="720">
</p>

The CPU writes the matrix addresses and size into the accelerator's control registers, starts it, and polls for completion. The accelerator fetches operands through a one-line DMA cache on the coherent L2 bus, so its traffic shares the CPU's L2 and DRAM, and its writes stay coherent without software cache flushes.

For each P×P output tile, the device runs four phases in order:

1. **LoadA:** P rows of A
2. **LoadB:** P columns of B
3. **Compute:** N + 2P − 2 clocks of skewed systolic flow, including fill and drain
4. **Store:** the P×P results

There is one outstanding memory request at a time, and no overlap between transfers and compute.

## Results

<p align="center">
  <img src="docs/figures/speedup.png" alt="Bar chart of simulated speedup at P=16 and 64-byte requests for N=64, 128 and 256 under low, nominal and high cache profiles; peak 292x at N=128 nominal" width="720">
</p>

The highest ratio is not always the fastest run. At N = 128 the high-cache profile finishes sooner (0.377 ms vs 0.421 ms), but its CPU baseline also speeds up, so the ratio drops to 194×.

<p align="center">
  <img src="docs/figures/scaling.png" alt="Line chart of offload latency versus array size at N=128, nominal caches, for 4-byte and 64-byte requests; latency falls at every step, labels show speedup from 22x to 292x" width="720">
</p>

Latency falls with array size in all 18 (size, cache, request-cap) groups. The 64-byte cap helps about 1.4–2.2× at N = 128, not 16×, because both caps fetch the same cache lines and most 4-byte requests hit the one-line DMA cache.

<p align="center">
  <img src="docs/figures/cycles.png" alt="Stacked bars showing memory/controller cycles at 93.15, 97.59 and 99.44 percent of active accelerator cycles, with compute taking the remainder" width="720">
</p>

In the peak run, DRAM served only 128 bytes during the timed region: the three 128×128 matrices fit in the 256 KiB L2. The waiting comes from serialized L2 round trips, not from exhausted DRAM bandwidth.

More plots are in [`eel5764/results/plots/`](eel5764/results/plots) and [`eel5764-cpu-accel/runs/full_check/`](eel5764-cpu-accel/runs/full_check).

## Repository map

```text
GEMM-systolic-array-accelerator/
├── Deliverables/                 Proposal, presentation slides and final report
├── docs/figures/                 README images (src/ holds their LaTeX sources)
├── eel5764/                      Stage 1: CPU baseline and analytical model
│   ├── gemm.cpp                  Scalar int32 GEMM with gem5 ROI markers
│   ├── configs/gemm_se.py        gem5 system configuration
│   ├── analysis.py, plot.py      Analytical model, CSV generation, plotting
│   ├── run.sh                    Build and run all nine CPU configurations
│   └── results/                  Per-run gem5 output, summary CSVs and plots
├── eel5764-cpu-accel/            Stage 2: gem5 accelerator
│   ├── gem5/                     EelSystolic SimObject (accel, kernel, retry gate)
│   ├── software/                 RISC-V host programs (CPU baseline and offload)
│   ├── configs/run_cpu_accel.py  gem5 system with the accelerator attached
│   ├── scripts/                  Install, sweep, metrics parser and plotting
│   ├── tests/, validation/       Kernel and parser tests with saved logs
│   └── runs/full_check/          The 63-run sweep: summary.csv, manifest, plots
└── eel5764-rtl/                  Stage 3: Verilog RTL
    ├── rtl/                      pe, array, buffer_bank, accelerator, selftest_top, board_top
    ├── rtl/tb/                   tb_accelerator.sv and tb_selftest.sv
    └── fpga/                     Quartus project and build reports (MAX 10, P = 4)
```

## Reproducing the results

### Replot from the saved results (no gem5 needed)

You only need Python 3 with `matplotlib`.

```bash
python3 -m pip install matplotlib

# Stage 1: analytical and CPU plots
python3 eel5764/plot.py --results eel5764/results

# Stage 2: accelerator, comparison and model-check plots
cd eel5764-cpu-accel
python3 scripts/plots.py --results runs/full_check
python3 scripts/plot_metrics.py --results runs/full_check \
        --historical ../eel5764/results/cpu_metrics.csv --out runs/full_check/plot_metrics_final
python3 scripts/plot_model_comparison.py --results runs/full_check \
        --analytical ../eel5764/results --out runs/full_check/plots_model_comparison
```

### Rerun the simulations (gem5 needed)

Rerunning needs the following:
- A RISC-V gem5 build (`build/RISCV/gem5.opt`)
- The `riscv64-linux-gnu-g++` cross-compiler
- Python 3

The scripts default to the authors' gem5 location, so pass your own path:

```bash
# Stage 1: nine CPU runs
GEM5_ROOT=/path/to/gem5 bash eel5764/run.sh

# Stage 2: build the RISC-V host programs, add the device to gem5, then run the sweep
cd eel5764-cpu-accel
make                                    # builds build/cpu_gemm and build/accel_gemm
python3 scripts/install.py --gem5 /path/to/gem5 --build
python3 scripts/sweep_cpu_accel.py --gem5 /path/to/gem5/build/RISCV/gem5.opt --out runs/my_sweep
```

The gem5 source tree itself is not included in this repository. 

### RTL simulation

The testbenches run in Questa or Icarus Verilog. For example, with Icarus:

```bash
cd eel5764-rtl/rtl
iverilog -g2012 -o tb_accel tb/tb_accelerator.sv accelerator.v array.v pe.v buffer_bank.v && vvp tb_accel
iverilog -g2012 -o tb_self tb/tb_selftest.sv selftest_top.v board_top.v accelerator.v array.v pe.v buffer_bank.v && vvp tb_self
```

The first test prints `RTL_TOP_PASS P=4 N=17`. The second prints `FPGA_WRAPPER_PASS round=0 clocks=232` and the same line for round 1. To test other sizes, edit the `` `define P `` and `` `define N `` lines at the top of `tb_accelerator.sv`.

## Limitations

- **Simulated, not measured.** Speedups compare against a scalar, in-order gem5 CPU, not an optimized GEMM library.
- **Modeled clock.** The 1 GHz clock is a modeling assumption.
- **Simple controller.** The accelerator has one outstanding request and no transfer/compute overlap, so its memory share reflects this design rather than a limit of systolic arrays in general.
- **Fixed DRAM.** The "low/nominal/high" profiles vary cache sizes only. DRAM bandwidth was explored analytically, not in gem5.
- **RTL and FPGA scope.** The RTL is word-serial and unpipelined. The MAX 10 self-test build fits (22% of logic elements), and no hardware speedup is claimed.

## Documents

- [Final report](Deliverables/GEMM_Final_Report.pdf)
- [Project proposal](Deliverables/Swetha_Sivanesh_CA_Project_Proposal.pdf)
- [Presentation slides](Deliverables/GEMM_Project_Presentation.pptx) and [appendix](Deliverables/Appendix.pptx)
- The presentation video is attached to the [latest release](../../releases/latest).

## Authors

**Swetha Gendlur Nagarajan** and **Sivanesh Murthi**\

EEL 5764 Computer Architecture, University of Florida, Fall 2026

## License

Released under the [MIT License](LICENSE). gem5 is a separate project with its own license and is not included here. Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
