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

import argparse,pathlib,hashlib,json,shutil,subprocess,datetime
p=argparse.ArgumentParser();p.add_argument('--gem5',default='/mnt/gem5disk/gem5-files/gem5');p.add_argument('--build',action='store_true');p.add_argument('-j',type=int,default=2)
a=p.parse_args();tree=pathlib.Path(a.gem5).resolve();r=pathlib.Path(__file__).resolve().parents[1]
checks={'src/mem/port.hh':['class RequestPort','class ResponsePort'],
 'src/dev/io_device.hh':['class BasicPioDevice','Tick read','Tick write'],
 'src/sim/se_workload.hh':['allocPhysPages'],
 'src/sim/Process.py':['def map'],
 'src/base/statistics.hh':['namespace statistics']}
audit={}
for name,tokens in checks.items():
 f=tree/name
 if not f.is_file():raise SystemExit('Missing gem5 API file: '+str(f))
 text=f.read_text();missing=[x for x in tokens if x not in text]
 if missing:raise SystemExit(f'Unsupported gem5 API in {name}: missing {missing}')
 audit[name]={'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'required_tokens':tokens}
commit=subprocess.run(['git','rev-parse','HEAD'],cwd=tree,capture_output=True,text=True)
audit['git_commit']=commit.stdout.strip() if commit.returncode==0 else 'unavailable'
audit['tree']=str(tree)
(r/'validation').mkdir(exist_ok=True);(r/'validation/target_api.json').write_text(json.dumps(audit,indent=2)+'\n')
source=r/'gem5';dest=tree/'src/eel_systolic'
for x in source.iterdir():
 if x.is_file() and (dest/x.name).exists() and (dest/x.name).read_bytes()!=x.read_bytes():
  raise SystemExit('Existing different integration file: '+str(dest/x.name)+'; preserve it before reinstalling')
dest.mkdir(exist_ok=True)
for x in source.iterdir():
 if x.is_file():shutil.copy2(x,dest/x.name)
print('API preflight passed; installed',dest)
print('Preflight checks interface tokens, not C++ type compatibility; the build is the acceptance gate.')
if a.build:subprocess.run(['scons','build/RISCV/gem5.opt',f'-j{a.j}'],cwd=tree,check=True)
