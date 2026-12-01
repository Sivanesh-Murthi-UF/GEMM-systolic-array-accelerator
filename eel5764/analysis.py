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
import json
import math
from pathlib import Path

SIZES=(64,128,256)
ARRAYS=(4,8,16)
CACHES=('low','nominal','high')

def blocks(path):
    """Only accept complete gem5 dump blocks; never mix ROI and final counters."""
    result=[]; current=None
    for line in Path(path).read_text().splitlines():
        if 'Begin Simulation Statistics' in line:
            if current is not None: raise ValueError('Nested stats block')
            current={}
        elif 'End Simulation Statistics' in line:
            if current is None: raise ValueError('Unexpected stats end')
            result.append(current); current=None
        elif current is not None:
            parts=line.split('#',1)[0].split()
            if len(parts)>=2:
                try: value=float(parts[1])
                except ValueError: continue
                if parts[0] in current: raise ValueError('Duplicate stat '+parts[0])
                current[parts[0]]=value
    if current is not None: raise ValueError('Truncated stats dump')
    if not result: raise ValueError('No complete stats blocks')
    return result

def pick(stats, names, required=False):
    for name in names:
        if name in stats and math.isfinite(stats[name]): return stats[name],name
    if required: raise ValueError('Missing finite stat: '+', '.join(names))
    return None,''

def ratio(x,y):
    return x/y if x is not None and y is not None and y>0 else None

def cpu_row(directory):
    meta=json.loads((directory/'roi.json').read_text())
    if not meta.get('verified_exit'): raise ValueError('Unverified run')
    if meta['stats_block']!=0: raise ValueError('Expected ROI in first block')
    n=meta['n']; cache=meta['cache']
    if directory.name!=f'{cache}_N{n}': raise ValueError('Run name/metadata mismatch')
    if f'VERIFY PASS N={n} ' not in (directory/'run.log').read_text():
        raise ValueError('Missing benchmark verification')
    st=blocks(directory/'stats.txt')[0]
    row=dict(n=n,cache=cache,scope='gem5_CPU_GEMM_ROI')
    sources={}
    def get(label,names,required=False):
        v,key=pick(st,names,required); row[label]=v; sources[label]=key
        return v
    cycles=get('cpu_cycles',['system.cpu.numCycles'],True)
    inst=get('instructions',['system.cpu.exec_context.thread_0.numInsts',
         'system.cpu.committedInsts','system.cpu.numInsts','simInsts'],True)
    ticks=get('roi_ticks',['simTicks'],True)
    freq,_=pick(st,['simFreq'],True)
    if freq<=0: raise ValueError('Invalid simFreq')
    seconds=ticks/freq
    row['roi_seconds']=seconds
    if cycles<=0 or inst<=0 or seconds<=0: raise ValueError('Nonpositive ROI')
    if ticks!=meta['roi_end_tick']-meta['roi_start_tick']:
        raise ValueError('ROI ticks do not match stats duration')
    row.update(ipc=inst/cycles,cpi=cycles/inst)
    for obj in ('icache','dcache','l2'):
        family=next((f for f in ('overall','demand') if all(
            f'system.{obj}.{f}{m}::total' in st for m in ('Accesses','Misses'))), 'overall')
        for metric in ('Accesses','Misses'):
            get(obj+'_'+metric.lower(),[f'system.{obj}.{family}{metric}::total'])
        row[obj+'_counter_family']=family
        row[obj+'_miss_rate']=ratio(row[obj+'_misses'],row[obj+'_accesses'])
    # Controller system-side traffic only. Do not substitute DRAM burst bytes.
    reads=get('mem_read_bytes',['system.mem_ctrl.bytesReadSys'])
    writes=get('mem_write_bytes',['system.mem_ctrl.bytesWrittenSys'])
    row['mem_total_bytes']=reads+writes if reads is not None and writes is not None else None
    row['mem_average_GB_s']=ratio(row['mem_total_bytes'],seconds*1e9)
    row['cpu_GMAC_s']=n**3/seconds/1e9
    row['stat_sources_json']=json.dumps(sources,sort_keys=True)
    row['missing_fields']=';'.join(k for k,v in row.items() if v is None)
    return row

def model(n,p,hz=1e9):
    """Sequential output tiles, full K reduction, 1 MAC/PE/cycle."""
    if min(n,p,hz)<=0: raise ValueError('Positive n, p, hz required')
    cycles=traffic=0
    for i in range(0,n,p):
        m=min(p,n-i)
        for j in range(0,n,p):
            width=min(p,n-j)
            cycles+=n+m+width-2
            traffic+=4*(m*n+n*width+m*width)
    macs=n**3
    return dict(n=n,array=p,scope='analytical_output_stationary',
        clock_hz=hz,macs=macs,compute_cycles=cycles,
        compute_seconds=cycles/hz,pe_utilization=macs/(p*p*cycles),
        compute_GMAC_s=macs*hz/cycles/1e9,compute_GOPS=2*macs*hz/cycles/1e9,
        assumed_external_bytes=traffic,
        required_average_GB_s=traffic*hz/cycles/1e9)

def sensitivity(base,gb_s):
    if gb_s<=0: raise ValueError('Positive bandwidth required')
    r=dict(base)
    memory=base['assumed_external_bytes']/(gb_s*1e9)
    lower=max(base['compute_seconds'],memory)
    serial=base['compute_seconds']+memory
    r.update(scope='analytical_bandwidth_sensitivity',assumed_bandwidth_GB_s=gb_s,
        transfer_seconds=memory,perfect_overlap_seconds=lower,
        no_overlap_seconds=serial,
        perfect_overlap_GMAC_s=base['macs']/lower/1e9,
        no_overlap_GMAC_s=base['macs']/serial/1e9,
        perfect_overlap_utilization=base['macs']/(base['array']**2*lower*base['clock_hz']),
        limiting_term='bandwidth' if memory>base['compute_seconds'] else 'compute')
    return r

def write_csv(path,rows):
    if not rows: raise ValueError('No CSV rows')
    with Path(path).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--results',type=Path,default=Path(__file__).parent/'results')
    p.add_argument('--model-only',action='store_true')
    p.add_argument('--array-hz',type=float,default=1e9)
    a=p.parse_args(); a.results.mkdir(parents=True,exist_ok=True)
    models=[model(n,p,a.array_hz) for n in SIZES for p in ARRAYS]
    write_csv(a.results/'systolic_compute.csv',models)
    sweeps=[sensitivity(m,b) for m in models for b in (1,4,16)]
    write_csv(a.results/'bandwidth_sensitivity.csv',sweeps)
    if not a.model_only:
        cpus=[cpu_row(a.results/f'{c}_N{n}') for c in CACHES for n in SIZES]
        for r in cpus:
            if r['missing_fields']:
                print(f"WARNING {r['cache']} N={r['n']}: missing {r['missing_fields']}")
        for r in cpus:
            nominal=next(x for x in cpus if x['n']==r['n'] and x['cache']=='nominal')
            r['cpu_speedup_vs_nominal']=nominal['roi_seconds']/r['roi_seconds']
        write_csv(a.results/'cpu_metrics.csv',cpus)
        joined=[]
        for c in cpus:
            for m in models:
                if c['n']==m['n']:
                    joined.append(dict(n=c['n'],cache=c['cache'],array=m['array'],
                        cpu_roi_seconds=c['roi_seconds'],
                        analytical_compute_seconds=m['compute_seconds'],
                        ideal_compute_only_latency_ratio=c['roi_seconds']/m['compute_seconds'],
                        interpretation='hypothetical ratio; excludes accelerator transfers and overhead'))
        write_csv(a.results/'comparison.csv',joined)
    print('CSV files written to',a.results.resolve())
if __name__=='__main__': main()
