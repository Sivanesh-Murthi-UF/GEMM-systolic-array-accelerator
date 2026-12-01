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
COLORS = dict(low='tab:blue', nominal='tab:orange', high='tab:green')
METRICS = (
    ('compute_cycles', 'Compute-phase cycles'),
    ('compute_GMAC_s', 'Compute-phase throughput (GMAC/s)'),
    ('pe_utilization', 'Compute-phase PE utilization'),
    ('required_average_GB_s', 'Payload / compute time (GB/s): required rate'),
)


def read(path):
    with Path(path).open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def value(row, key, positive=False):
    try:
        v = float(row[key])
    except (KeyError, ValueError, TypeError) as e:
        raise ValueError(f'Missing/invalid {key}') from e
    if not math.isfinite(v) or v < 0 or (positive and v <= 0):
        raise ValueError(f'Invalid {key}: {v}')
    return v


def accelerator(row, hz):
    n, p = int(value(row, 'n', True)), int(value(row, 'array', True))
    compute = value(row, 'compute_cycles', True)
    total = value(row, 'accel_total_cycles', True)
    memory = value(row, 'memory_stall_cycles')
    if not math.isclose(compute + memory, total):
        raise ValueError('Compute + memory cycles != active cycles')
    payload = value(row, 'readBytes') + value(row, 'writeBytes')
    seconds = total / hz
    return dict(n=n, array=p, memory=row['memory'], dma_bytes=int(value(row, 'dma_bytes', True)),
                clock_hz=hz, macs=n**3, compute_cycles=compute,
                compute_GMAC_s=n**3 * hz / compute / 1e9,
                pe_utilization=n**3 / (p*p*compute),
                required_average_GB_s=payload * hz / compute / 1e9,
                payload_bytes=payload, active_cycles=total,
                active_GMAC_s=n**3 / seconds / 1e9,
                achieved_payload_GB_s=payload / seconds / 1e9,
                application_GMAC_s=n**3 / value(row, 'end_to_end_seconds', True) / 1e9)


def save(fig, path, note):
    fig.text(0.5, 0.015, note, ha='center', fontsize=8)
    fig.tight_layout(rect=(0, 0.15, 1, 0.92))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def generate(acc, models, sweep, cpus, out):
    ns = sorted({r['n'] for r in acc})
    ps = sorted({r['array'] for r in acc})
    pairs = sorted({(r['memory'], r['dma_bytes']) for r in acc})
    for comparison in (False, True):
        target = out / ('comparison' if comparison else 'accelerator')
        target.mkdir(parents=True, exist_ok=True)
        for metric, label in METRICS:
            fig, axes = plt.subplots(1, len(ns), figsize=(5.4*len(ns), 5), squeeze=False)
            for ax, n in zip(axes[0], ns):
                if comparison:
                    group = sorted((r for r in models if r['n']==n), key=lambda r:r['array'])
                    ax.plot([r['array'] for r in group], [r[metric] for r in group],
                            'ks:', linewidth=2.5, label='Analytical compute model', zorder=5)
                for memory, dma in pairs:
                    group = sorted((r for r in acc if r['n']==n and r['memory']==memory
                                    and r['dma_bytes']==dma), key=lambda r:r['array'])
                    ax.plot([r['array'] for r in group], [r[metric] for r in group],
                            marker='o', color=COLORS[memory], linestyle='--' if dma==64 else '-',
                            label=f'gem5 {memory}, D={dma}B')
                ax.set(title=f'N={n}', xlabel='Array side P', ylabel=label)
                ax.set_xticks(ps); ax.grid(alpha=0.25); ax.set_ylim(bottom=0)
                if metric=='pe_utilization': ax.set_ylim(0, 1)
                ax.legend(fontsize=7)
            fig.suptitle(('Analytical vs Accelerated GEMM: ' if comparison else 'Accelerator: ')+label)
            note = ''
            if metric=='required_average_GB_s':
                note=''
            save(fig, target/f'{metric}.png', note)

        # Same array-size axes as original bandwidth_sensitivity.png, but the
        # actual runs vary cache/transaction size, not prescribed GB/s limits.
        fig, axes = plt.subplots(1, len(ns), figsize=(5.6*len(ns), 5.8), squeeze=False)
        for ax, n in zip(axes[0], ns):
            if comparison:
                for b in sorted({r['assumed_bandwidth_GB_s'] for r in sweep}):
                    group=sorted((r for r in sweep if r['n']==n and r['assumed_bandwidth_GB_s']==b),
                                 key=lambda r:r['array'])
                    ax.plot([r['array'] for r in group], [r['perfect_overlap_GMAC_s'] for r in group],
                            linestyle=':', marker='s', label=f'Analytical perfect overlap, assumed {b:g} GB/s')
            for memory,dma in pairs:
                group=sorted((r for r in acc if r['n']==n and r['memory']==memory and r['dma_bytes']==dma),
                             key=lambda r:r['array'])
                ax.plot([r['array'] for r in group], [r['active_GMAC_s'] for r in group],
                        color=COLORS[memory], linestyle='--' if dma==64 else '-', marker='o',
                        label=f'Accelerator: {memory}, {dma}B')
            for memory in CACHES:
                cpu=[r for r in cpus if int(r['n'])==n and r['memory']==memory]
                if cpu:
                    t=value(cpu[0], 'end_to_end_seconds', True)
                    ax.axhline(n**3/t/1e9, color=COLORS[memory], linestyle='-.', alpha=.6,
                               label=f'Controlled CPU: {memory}')
            ax.set(title=f'N={n}', xlabel='Array side P', ylabel='Throughput (GMAC/s)')
            ax.set_xticks(ps); ax.set_ylim(bottom=0); ax.grid(alpha=.25); ax.legend(fontsize=6)
        fig.suptitle('Analytical vs Accelerated GEMM' if comparison
                     else 'Accelerator throughput across cache/transfer configurations')
        save(fig, target/'bandwidth_sensitivity.png',
             '')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,required=True,help='Full sweep directory with summary.csv')
    p.add_argument('--analytical',type=Path,required=True,help='Directory containing systolic_compute.csv and bandwidth_sensitivity.csv')
    p.add_argument('--out',type=Path)
    p.add_argument('--accel-hz',type=float,default=None,help='Only needed if saved roi.json files are unavailable')
    a=p.parse_args()
    raw=read(a.results/'summary.csv'); acc=[]
    for r in raw:
        if r['mode']!='accel': continue
        meta=a.results/r.get('run','')/'roi.json'
        if meta.is_file():
            import json
            hz=float(json.loads(meta.read_text())['accel_hz'])
            if a.accel_hz is not None and not math.isclose(hz,a.accel_hz):
                p.error('--accel-hz disagrees with metadata')
        elif a.accel_hz is not None: hz=a.accel_hz
        else: p.error('Missing run roi.json: provide the verified --accel-hz (original sweep: 1000000000)')
        if not math.isfinite(hz) or hz<=0: p.error('Invalid accelerator frequency')
        acc.append(accelerator(r,hz))
    if not acc: p.error('No accelerator rows')
    models=[]
    for r in read(a.analytical/'systolic_compute.csv'):
        models.append({k:value(r,k,True) for k in ('n','array','clock_hz','compute_cycles','compute_GMAC_s',
                                                     'pe_utilization','required_average_GB_s','assumed_external_bytes')})
    sweep=[]
    for r in read(a.analytical/'bandwidth_sensitivity.csv'):
        sweep.append({k:value(r,k,True) for k in ('n','array','assumed_bandwidth_GB_s','perfect_overlap_GMAC_s')})
    for r in acc:
        match=[m for m in models if m['n']==r['n'] and m['array']==r['array']]
        if len(match)!=1: p.error('Missing/duplicate analytical N/P case')
        if not math.isclose(match[0]['clock_hz'],r['clock_hz']): p.error('Model and accelerator clocks differ; regenerate model at same frequency')
    out=a.out or a.results/'plots_model_comparison'
    generate(acc,models,sweep,[r for r in raw if r['mode']=='cpu'],out)
    with (out/'accelerator_metrics.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(acc[0])); w.writeheader(); w.writerows(acc)
    checks=[]
    for r in acc:
        m=next(m for m in models if m['n']==r['n'] and m['array']==r['array'])
        checks.append(dict(n=r['n'],array=r['array'],memory=r['memory'],dma_bytes=r['dma_bytes'],
                           compute_cycles_delta=r['compute_cycles']-m['compute_cycles'],
                           payload_bytes_delta=r['payload_bytes']-m['assumed_external_bytes']))
    with (out/'model_checks.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(checks[0])); w.writeheader(); w.writerows(checks)
    print(f'Created 5 accelerator + 5 comparison plots in {out.resolve()}')


if __name__=='__main__': main()
