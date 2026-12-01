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

import argparse,csv,json,pathlib,subprocess,hashlib
from metrics import parse
p=argparse.ArgumentParser()
p.add_argument('--gem5',default='/mnt/gem5disk/gem5-files/gem5/build/RISCV/gem5.opt')
p.add_argument('--out',required=True);p.add_argument('--smoke',action='store_true')
p.add_argument('--dma-options',type=int,nargs='+',choices=[4,64],default=[4,64]);p.add_argument('--timeout',type=int,default=3600)
a=p.parse_args();r=pathlib.Path(__file__).resolve().parents[1];out=pathlib.Path(a.out).resolve()
if out.exists():raise SystemExit('Use a completely fresh output directory: '+str(out))
exe=pathlib.Path(a.gem5).resolve()
for f in [exe,r/'build/cpu_gemm',r/'build/accel_gemm']:
 if not f.is_file():raise SystemExit('Missing executable: '+str(f))
out.mkdir(parents=True)
manifest={'gem5':str(exe),'sha256':{str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in [exe,r/'build/cpu_gemm',r/'build/accel_gemm']},
 'source_sha256':{f.relative_to(r).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for d in ['gem5','configs','software','scripts'] for f in (r/d).glob('*') if f.is_file()},'commands':[]}
rows=[]
def save():
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 if rows:
  with (out/'summary.csv').open('w',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def run(n,memory,mode,size=4,dma=4):
 name=f'{mode}_{memory}_N{n}_P{size}_D{dma}';d=out/name;d.mkdir()
 cmd=[str(exe),'--outdir='+str(d),str(r/'configs/run_cpu_accel.py'),'--n',str(n),'--array',str(size),'--memory',memory,'--mode',mode,'--dma-bytes',str(dma)]
 manifest['commands'].append(cmd);save()
 with (d/'run.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=a.timeout)
 row=parse(d);row['run']=name;return row
for n in ([5] if a.smoke else [64,128,256]):
 for memory in ['low','nominal','high']:
  base=run(n,memory,'cpu');base['speedup']=1.;rows.append(base);save()
  for size in [4,8,16]:
   for dma in a.dma_options:
    row=run(n,memory,'accel',size,dma);row['speedup']=base['end_to_end_seconds']/row['end_to_end_seconds'];rows.append(row);save()
    print('PASS',row['run'],'speedup',row['speedup'],flush=True)
print('Wrote',out/'summary.csv')
