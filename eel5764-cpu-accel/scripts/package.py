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

import pathlib,zipfile,hashlib
r=pathlib.Path(__file__).resolve().parents[1]
def included(p):
 rel=p.relative_to(r)
 return p.is_file() and not any(x in rel.parts for x in ['.tools','__pycache__','build','runs','tmp']) and p.name!='SHA256SUMS' and p.suffix not in ['.zip','.pyc']
files=sorted([p for p in r.rglob('*') if included(p)],key=lambda p:p.relative_to(r).as_posix())
(r/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(r).as_posix()+'\n' for p in files))
files.append(r/'SHA256SUMS');archive=r.parent/'eel5764-cpu-accel.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for p in files:
  info=zipfile.ZipInfo('eel5764-cpu-accel/'+p.relative_to(r).as_posix(),date_time=(2026,11,11,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
  z.writestr(info,p.read_bytes())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for line in (r/'SHA256SUMS').read_text().splitlines():
  digest,name=line.split('  ',1)
  assert hashlib.sha256(z.read('eel5764-cpu-accel/'+name)).hexdigest()==digest
print(archive);print('Files:',len(files),'Bytes:',archive.stat().st_size);print('SHA256:',hashlib.sha256(archive.read_bytes()).hexdigest())
