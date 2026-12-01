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

import argparse,pathlib,subprocess,json
p=argparse.ArgumentParser();p.add_argument('--gem5',default='/mnt/gem5disk/gem5-files/gem5/build/RISCV/gem5.opt');p.add_argument('--out',required=True);p.add_argument('--full',action='store_true');a=p.parse_args()
r=pathlib.Path(__file__).resolve().parents[1];out=pathlib.Path(a.out).resolve()
if out.exists():raise SystemExit('Use a fresh test directory')
out.mkdir(parents=True);records=[]
cases=[(n,size,memory,dma,False) for n in ([1,5,17,64,128,256] if a.full else [5]) for size in [4,8,16] for memory in (['low','nominal','high'] if a.full else ['nominal']) for dma in [4,64]]
cases += [(5,4,'nominal',4,True)]
for n,size,memory,dma,retry in cases:
 d=out/f'n{n}_p{size}_{memory}_d{dma}_retry{int(retry)}';d.mkdir()
 cmd=[str(pathlib.Path(a.gem5).resolve()),'--outdir='+str(d),str(r/'configs/run_cpu_accel.py'),'--mode','test','--n',str(n),'--array',str(size),'--memory',memory,'--dma-bytes',str(dma)]
 if retry:cmd+=['--retry-test']
 with (d/'run.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=3600)
 log=(d/'run.log').read_text();meta=json.loads((d/'roi.json').read_text())
 if f'DEVICE_TESTS PASS N={n}' not in log or not meta['verified_exit']:raise RuntimeError('Device test failed')
 if retry and 'RETRY_TEST PASS' not in log:raise RuntimeError('Retry path not confirmed')
 records.append(dict(n=n,array=size,memory=memory,dma_bytes=dma,retry_injection=retry,passed=True))
 (out/'tests.json').write_text(json.dumps(records,indent=2)+'\n');print('PASS',d.name,flush=True)
