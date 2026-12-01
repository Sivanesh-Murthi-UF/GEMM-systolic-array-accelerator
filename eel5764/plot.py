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

def rows(path):
    with path.open() as f: return list(csv.DictReader(f))
def save(path):
    plt.tight_layout(); plt.savefig(path,dpi=160); plt.close()
def main():
    p=argparse.ArgumentParser(); p.add_argument('--results',type=Path,required=True)
    a=p.parse_args(); out=a.results/'plots'; out.mkdir(exist_ok=True)
    data=rows(a.results/'systolic_compute.csv')
    for metric,label in [('compute_cycles','Compute cycles'),('pe_utilization','PE utilization'),
                          ('compute_GMAC_s','Throughput (GMAC/s)'),
                          ('required_average_GB_s','Assumed traffic / compute time (GB/s)')]:
        plt.figure(figsize=(7,4))
        for n in (64,128,256):
            r=[x for x in data if int(x['n'])==n]
            plt.plot([int(x['array']) for x in r],[float(x[metric]) for x in r],'o-',label=f'N={n}')
        plt.xticks([4,8,16]); plt.xlabel('Array side P'); plt.ylabel(label)
        plt.title('Analytical output-stationary compute model'); plt.legend()
        save(out/f'{metric}.png')
    sweep=rows(a.results/'bandwidth_sensitivity.csv')
    fig,axes=plt.subplots(1,3,figsize=(12,4))
    for ax,n in zip(axes,(64,128,256)):
        for b in (1,4,16):
            r=[x for x in sweep if int(x['n'])==n and float(x['assumed_bandwidth_GB_s'])==b]
            ax.plot([int(x['array']) for x in r],[float(x['perfect_overlap_GMAC_s']) for x in r],'o-',label=f'{b} GB/s')
        ax.set(title=f'N={n}',xlabel='Array side P',ylabel='Estimated GMAC/s')
        ax.set_xticks([4,8,16]); ax.legend()
    fig.suptitle('Bandwidth sensitivity')
    save(out/'bandwidth_sensitivity.png')
    cpu=a.results/'cpu_metrics.csv'
    if cpu.exists():
        data=rows(cpu)
        metrics = [
            ('cpu_cycles', 'CPU cycles', 'cpu_cpu_cycles.png', 1),
            ('roi_seconds', 'GEMM execution latency (ms)', 'cpu_execution_latency.png', 1e3),
            ('ipc', 'CPU instructions / cycle', 'cpu_ipc.png', 1),
            ('cpi', 'CPU cycles / instruction', 'cpu_cpi.png', 1),
            ('dcache_miss_rate', 'CPU L1-D cache miss rate', 'cpu_dcache_miss_rate.png', 1),
            ('mem_total_bytes', 'Controller system-side traffic (bytes)', 'cpu_mem_total_bytes.png', 1),
            ('cpu_GMAC_s', 'GEMM throughput (GMAC/s)', 'cpu_throughput.png', 1),
            ('mem_average_GB_s', 'Average controller bandwidth (GB/s)',
             'cpu_memory_bandwidth.png', 1),
        ]
        for metric,label,filename,scale in metrics:
            fig,ax=plt.subplots(figsize=(7.5,4.6))
            for c in ('low','nominal','high'):
                selected=sorted((x for x in data if x['cache']==c),key=lambda x:int(x['n']))
                values=[float(x[metric])*scale if x.get(metric) else float('nan') for x in selected]
                if any(not math.isfinite(v) for v in values):
                    print(f'WARNING {c}: missing/nonfinite {metric}; plot contains gaps')
                ax.plot([int(x['n']) for x in selected],values,'o-',label=c)
            ax.set(xlabel='GEMM dimension N',ylabel=label,
                   title='Standalone CPU baseline (gemm.cpp)')
            ax.set_xticks([64,128,256]); ax.grid(alpha=0.25); ax.legend()
            #if metric=='dcache_miss_rate': ax.set_ylim(0,1)
            #else: ax.set_ylim(bottom=0)
            #note='ROI excludes initialization and verification'
            #if metric=='mem_average_GB_s':
            #    note='Read + write controller bytes / ROI time'
            #if metric=='mem_total_bytes':
            #    note='Read + write controller bytes during ROI'
            #fig.text(0.5,0.015,note,ha='center',fontsize=8)
            fig.tight_layout()
            fig.savefig(out/filename,dpi=160)
            plt.close(fig)
    print('Plots written to',out.resolve())
if __name__=='__main__': main()
