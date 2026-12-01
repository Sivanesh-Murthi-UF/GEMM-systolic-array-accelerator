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

import argparse,csv,pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('--results',required=True);a=p.parse_args();r=pathlib.Path(a.results)
with (r/'summary.csv').open() as f:rows=list(csv.DictReader(f))
acc=[x for x in rows if x['mode']=='accel']
if not acc:raise SystemExit('No accelerator results')
for x in acc:
 for k in ['n','array','dma_bytes']:x[k]=int(x[k])
 for k in ['speedup','pe_compute_utilization','accel_total_cycles','cpu_and_offload_overhead_share','compute_cycles','memory_stall_cycles']:x[k]=float(x[k])
out=r/'plots';out.mkdir(exist_ok=True)
ns=sorted({x['n'] for x in acc});ps=sorted({x['array'] for x in acc});ds=sorted({x['dma_bytes'] for x in acc})
colors={4:'tab:blue',8:'tab:orange',16:'tab:green'}
def save(fig,name):fig.tight_layout();fig.savefig(out/name,dpi=170);plt.close(fig)
fig,axes=plt.subplots(1,len(ns),figsize=(5*len(ns),4),squeeze=False)
for ax,n in zip(axes[0],ns):
 for memory in ['low','nominal','high']:
  for dma in ds:
   group=sorted([x for x in acc if x['n']==n and x['memory']==memory and x['dma_bytes']==dma],key=lambda x:x['array'])
   ax.plot([x['array'] for x in group],[x['speedup'] for x in group],marker='o',linestyle='-' if dma==4 else '--',label=f'{memory}, {dma}B')
 ax.axhline(1,color='gray',linewidth=.8);ax.set(title=f'N={n}',xlabel='Array dimension P',ylabel='End-to-end speedup vs matched CPU');ax.set_xticks(ps);ax.legend(fontsize=8)
save(fig,'speedup_vs_array.png')
for metric,label,name in [('pe_compute_utilization','Compute PE utilization','utilization_vs_n.png'),('cpu_and_offload_overhead_share','ROI share outside active accelerator','overhead_share_vs_n.png')]:
 fig,ax=plt.subplots(figsize=(7,4))
 for size in ps:
  for dma in ds:
   group=sorted([x for x in acc if x['memory']=='nominal' and x['array']==size and x['dma_bytes']==dma],key=lambda x:x['n'])
   ax.plot([x['n'] for x in group],[x[metric] for x in group],marker='o',color=colors[size],linestyle='-' if dma==4 else '--',label=f'P={size}, {dma}B')
 ax.set(xlabel='GEMM N',ylabel=label,title='Nominal cache hierarchy');ax.legend();save(fig,name)
fig,axes=plt.subplots(1,len(ns),figsize=(5*len(ns),4),squeeze=False)
for ax,n in zip(axes[0],ns):
 for size in ps:
  for dma in ds:
   group=[next(x for x in acc if x['n']==n and x['array']==size and x['dma_bytes']==dma and x['memory']==m)for m in ['low','nominal','high']]
   ax.plot(['low','nominal','high'],[x['accel_total_cycles'] for x in group],marker='o',color=colors[size],linestyle='-' if dma==4 else '--',label=f'P={size}, {dma}B')
 ax.set(title=f'N={n}',ylabel='Active accelerator cycles',xlabel='Cache configuration');ax.legend(fontsize=8)
save(fig,'accelerator_cycles_vs_memory.png')
for n in ns:
 group=sorted([x for x in acc if x['n']==n],key=lambda x:(x['memory'],x['array'],x['dma_bytes']))
 fig,ax=plt.subplots(figsize=(12,5));xx=list(range(len(group)))
 ax.bar(xx,[x['compute_cycles'] for x in group],label='Compute')
 ax.bar(xx,[x['memory_stall_cycles'] for x in group],bottom=[x['compute_cycles'] for x in group],label='DMA wait / controller')
 ax.set_xticks(xx,[f"{x['memory']}\nP{x['array']} D{x['dma_bytes']}" for x in group],rotation=60,ha='right',fontsize=8)
 ax.set(ylabel='Active accelerator cycles',title=f'Compute and memory/controller phases, N={n}');ax.legend();save(fig,f'compute_vs_memory_N{n}.png')
print('Plots:',out)
