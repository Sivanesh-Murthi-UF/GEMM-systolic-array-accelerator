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

import argparse
import csv
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

CACHES = ('low', 'nominal', 'high')
METRICS = (
    ('cpu_cycles', 'CPU cycles'),
    ('execution_latency', 'GEMM execution latency (ms)'),
    ('ipc', 'CPU instructions / cycles'),
    ('cpi', 'CPU cycles / instruction'),
    ('dcache_miss_rate', 'CPU L1-D cache miss rate'),
    ('memory_total_bytes', 'Controller system-side traffic (bytes))'),
    ('throughput', 'Application GEMM throughput (GMAC/s)'),
    ('memory_bandwidth', 'Average controller bandwidth (GB/s)'),
)


def number(row, name):
    try:
        value = float(row[name])
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f'Missing/invalid {name}: {row.get(name)!r}') from e
    if not math.isfinite(value) or value < 0:
        raise ValueError(f'Nonfinite/negative {name}: {value}')
    return value


def normalize(row, historical=False):
    n = number(row, 'n')
    if n != int(n) or n < 1:
        raise ValueError('Invalid N')
    memory = row['cache' if historical else 'memory']
    if memory not in CACHES:
        raise ValueError(f'Unknown cache configuration: {memory}')
    mode = 'historical' if historical else row['mode']
    if mode not in ('historical', 'cpu', 'accel'):
        raise ValueError(f'Unknown mode: {mode}')
    seconds = number(row, 'roi_seconds' if historical else 'end_to_end_seconds')
    cycles, instructions = number(row, 'cpu_cycles'), number(row, 'instructions')
    if min(seconds, cycles, instructions) <= 0:
        raise ValueError('ROI seconds, cycles and instructions must be positive')
    accesses, misses = number(row, 'dcache_accesses'), number(row, 'dcache_misses')
    if misses > accesses:
        raise ValueError('L1-D misses exceed accesses')
    read = number(row, 'mem_read_bytes' if historical else 'controller_read_bytes')
    write = number(row, 'mem_write_bytes' if historical else 'controller_write_bytes')
    p = 0 if historical else number(row, 'array')
    dma = 0 if historical else number(row, 'dma_bytes')
    if p != int(p) or dma != int(dma):
        raise ValueError('Array and transfer size must be integers')
    return dict(n=int(n), memory=memory, mode=mode, array=int(p), dma_bytes=int(dma),
                cpu_cycles=cycles, execution_latency=seconds * 1e3,
                ipc=instructions / cycles, cpi=cycles / instructions,
                dcache_miss_rate=misses / accesses if accesses else math.nan,
                memory_total_bytes=read + write, throughput=n**3 / seconds / 1e9,
                memory_bandwidth=(read + write) / seconds / 1e9)


def load(path, historical=False):
    with Path(path).open(newline='', encoding='utf-8-sig') as f:
        result = [normalize(row, historical) for row in csv.DictReader(f)]
    if not result:
        raise ValueError(f'Empty input: {path}')
    keys = set()
    for row in result:
        key = (row['mode'], row['memory'], row['n'])
        if row['mode'] == 'accel':
            key += (row['array'], row['dma_bytes'])
        if key in keys:
            raise ValueError(f'Duplicate configuration: {key}')
        keys.add(key)
    return result


def plot_set(rows, output, group):
    output.mkdir(parents=True, exist_ok=True)
    titles = dict(cpu='Controlled CPU (cpu_gemm.cpp)', accel='Accelerator (accel_gemm.cpp)',
                  comparison='Standalone CPU baseline (gemm.cpp), Controlled CPU (cpu_gemm.cpp) and Accelerator (accel_gemm.cpp)')
    pairs = sorted({(r['array'], r['dma_bytes']) for r in rows if r['mode'] == 'accel'})
    for metric, ylabel in METRICS:
        fig, axes = plt.subplots(1, 3, figsize=(16, 5.3))
        for ax, memory in zip(axes, CACHES):
            specifications = []
            if group == 'comparison':
                specifications.append(('historical', None, 'Standalone CPU baseline', '0.45', ':', 's'))
            if group in ('cpu', 'comparison'):
                specifications.append(('cpu', None, 'Controlled CPU', 'black', '-', 'o'))
            if group in ('accel', 'comparison'):
                for index, pair in enumerate(pairs):
                    p, dma = pair
                    color = {4: 'tab:blue', 8: 'tab:orange', 16: 'tab:green'}.get(p, f'C{index % 10}')
                    specifications.append(('accel', pair, f'Accelerator P={p}, D={dma}B',
                                           color, '--' if dma == 64 else '-', '^'))
            for mode, pair, label, color, style, marker in specifications:
                selected = sorted((r for r in rows if r['memory'] == memory and r['mode'] == mode
                                   and (pair is None or (r['array'], r['dma_bytes']) == pair)),
                                  key=lambda r: r['n'])
                if not selected:
                    continue
                ax.plot([r['n'] for r in selected], [r[metric] for r in selected],
                        label=label, color=color, linestyle=style, marker=marker, markersize=4)
            ax.set(title=f'{memory} cache', xlabel='GEMM dimension N', ylabel=ylabel)
            ax.set_xticks(sorted({r['n'] for r in rows}))
            ax.grid(alpha=0.25)
            if metric == 'dcache_miss_rate':
                ax.set_ylim(0, 1)
            elif metric in ('cpu_cycles', 'execution_latency', 'memory_total_bytes', 'memory_bandwidth'):
                ax.set_yscale('symlog', linthresh=1e-6 if metric == 'memory_bandwidth' else 1)
                ax.set_ylim(bottom=0)
            else:
                ax.set_ylim(bottom=0)
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(0.5, 0.055),
                   ncol=4, fontsize=8)
        fig.suptitle(titles[group])
        #note = 'ROI excludes initialization and correctness verification. Cache capacities vary; DRAM model is fixed.'
        if metric in ('ipc', 'cpi', 'dcache_miss_rate'):
            note = '*Accelerator MACs are not CPU instructions or CPU L1-D accesses.'
        elif metric == 'cpu_cycles':
            note = '*Elapsed ROI cycles are not accelerator compute cycles.'
        #elif metric in ('memory_total_bytes', 'memory_bandwidth'):
        #    note = 'Controller interface traffic includes all requestors; excludes later writebacks. Bandwidth is achieved average, not demand.'
        fig.text(0.5, 0.015, note, ha='center', fontsize=8)
        fig.tight_layout(rect=(0, 0.22, 1, 0.94))
        fig.savefig(output / f'{metric}.png', dpi=170)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True, help='Directory containing full sweep summary.csv')
    parser.add_argument('--historical', type=Path, required=True, help='Historical cpu_metrics.csv')
    parser.add_argument('--out', type=Path, help='Default: RESULTS/plots_metrics')
    parser.add_argument('--array', type=int, choices=(4, 8, 16), help='Optional accelerator filter')
    parser.add_argument('--dma-bytes', type=int, choices=(4, 64), help='Optional accelerator filter')
    args = parser.parse_args()
    rows = load(args.results / 'summary.csv')
    historical = load(args.historical, True)
    cpu = [r for r in rows if r['mode'] == 'cpu']
    acc = [r for r in rows if r['mode'] == 'accel'
           and (args.array is None or r['array'] == args.array)
           and (args.dma_bytes is None or r['dma_bytes'] == args.dma_bytes)]
    if not cpu or not acc:
        parser.error('Both CPU and selected accelerator results are required')
    expected = {(r['memory'], r['n']) for r in cpu}
    if expected != {(r['memory'], r['n']) for r in historical}:
        parser.error('Historical and matched CPU N/cache configurations differ')
    for pair in {(r['array'], r['dma_bytes']) for r in acc}:
        if expected != {(r['memory'], r['n']) for r in acc if (r['array'], r['dma_bytes']) == pair}:
            parser.error(f'Incomplete accelerator configurations for {pair}')
    out = args.out or args.results / 'plots_metrics'
    plot_set(cpu, out / 'cpu', 'cpu')
    plot_set(acc, out / 'accel', 'accel')
    plot_set(historical + cpu + acc, out / 'comparison', 'comparison')
    with (out / 'normalized_metrics.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(cpu[0]))
        writer.writeheader()
        writer.writerows(historical + cpu + acc)
    print(f'Created 24 metric plots and normalized_metrics.csv in {out.resolve()}')


if __name__ == '__main__':
    main()
