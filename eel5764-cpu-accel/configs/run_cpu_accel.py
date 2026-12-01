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

import argparse,json
from pathlib import Path
import m5
from m5.objects import *
p=argparse.ArgumentParser()
p.add_argument('--n',type=int,default=64)
p.add_argument('--array',type=int,choices=[4,8,16],default=4)
p.add_argument('--memory',choices=['low','nominal','high'],default='nominal')
p.add_argument('--mode',choices=['cpu','accel','test'],default='accel')
p.add_argument('--dma-bytes',type=int,choices=[4,64],default=4)
p.add_argument('--binary')
p.add_argument('--retry-test',action='store_true')
p.add_argument('--timeout-ticks',type=int,default=10**15)
a=p.parse_args()
if not 1<=a.n<=256:p.error('n must be 1..256')
if a.retry_test and a.mode!='test':p.error('--retry-test is test-only, not a performance configuration')
r=Path(__file__).resolve().parents[1]
binary=str(Path(a.binary).resolve()) if a.binary else str(r/'build'/dict(cpu='cpu_gemm',accel='accel_gemm',test='accel_tests')[a.mode])
if not Path(binary).is_file():p.error('Missing binary: '+binary)
s=System()
s.clk_domain=SrcClockDomain(clock='1GHz',voltage_domain=VoltageDomain())
s.mem_mode='timing';s.mem_ranges=[AddrRange('512MiB')];s.cache_line_size=64
s.cpu=RiscvTimingSimpleCPU();s.membus=SystemXBar();s.l2bus=L2XBar()
sizes={'low':('16KiB','128KiB'),'nominal':('32KiB','256KiB'),'high':('64KiB','512KiB')}
def cache(size,assoc,lat):
 return Cache(size=size,assoc=assoc,tag_latency=lat,data_latency=lat,response_latency=lat,mshrs=8,tgts_per_mshr=16)
s.icache=cache('32KiB',2,2);s.dcache=cache(sizes[a.memory][0],2,2);s.l2=cache(sizes[a.memory][1],8,20)
s.cpu.icache_port=s.icache.cpu_side;s.cpu.dcache_port=s.dcache.cpu_side
s.icache.mem_side=s.l2bus.cpu_side_ports;s.dcache.mem_side=s.l2bus.cpu_side_ports
s.l2.cpu_side=s.l2bus.mem_side_ports;s.l2.mem_side=s.membus.cpu_side_ports
s.system_port=s.membus.cpu_side_ports;s.cpu.createInterruptController()
s.mem_ctrl=MemCtrl(dram=DDR3_1600_8x8());s.mem_ctrl.dram.range=s.mem_ranges[0];s.mem_ctrl.port=s.membus.mem_side_ports
s.accel=EelSystolic(pio_addr=0x100000000,pio_latency='1ns',array_size=a.array,dma_bytes=a.dma_bytes)
s.accel.pio=s.membus.mem_side_ports
# Raw WriteReq must enter coherence through a cache, rather than being
# broadcast as an invalidation snoop. A one-line cache performs ownership
# acquisition / ReadEx, invalidation and partial-line merging correctly.
# This fixed cache is included in every configuration; it is idle in CPU mode.
s.dma_cache=cache('64B',1,1)
s.dma_cache.mem_side=s.l2bus.cpu_side_ports
if a.retry_test:
 s.retry_gate=EelRetryGate(every=17,delay_cycles=1000)
 s.accel.dma=s.retry_gate.cpu_side;s.retry_gate.mem_side=s.dma_cache.cpu_side
else:s.accel.dma=s.dma_cache.cpu_side
s.workload=SEWorkload.init_compatible(binary)
process=Process(cmd=[binary,str(a.n)])
s.cpu.workload=process;s.cpu.createThreads()
s.exit_on_work_items=True
root=Root(full_system=False,system=s)
m5.instantiate()
physical=int(s.accel.allocateBuffers())
# allocateBuffers uses the SAME SE physical page allocator as the process.
# Cacheable buffer mappings do not bypass CPU caches. PIO is uncached.
if not process.map(0x40000000,physical,0x100000,True):raise RuntimeError('Buffer mapping failed')
if not process.map(0x50000000,0x100000000,4096,False):raise RuntimeError('PIO mapping failed')
metadata=dict(n=a.n,array=a.array,memory=a.memory,mode=a.mode,dma_bytes=a.dma_bytes,
 cpu_hz=1e9,accel_hz=1e9,arena_pa=physical,arena_va=0x40000000,
 coherence='one-line DMA cache plus classic coherent L2XBar',dma_cache_bytes=64,dma_cache_assoc=1,dma_cache_latency_cycles=1,retry_test=a.retry_test,verified_exit=False)
def expect(cause):
 e=m5.simulate(a.timeout_ticks)
 if e.getCause()!=cause:raise RuntimeError(f'Expected {cause}, got {e.getCause()}')
 return e
if a.mode=='test':
 e=expect('exiting with last active thread context')
else:
 expect('workbegin');m5.stats.reset();begin=m5.curTick()
 expect('workend');end=m5.curTick();m5.stats.dump()
 metadata.update(roi_start_tick=begin,roi_end_tick=end,stats_block=0)
 e=expect('exiting with last active thread context')
if e.getCode()!=0:raise RuntimeError(f'Program failed with code {e.getCode()}')
metadata['verified_exit']=True
Path(m5.options.outdir,'roi.json').write_text(json.dumps(metadata,indent=2)+'\n')
print('RUN_PASS',a.mode,a.n,a.array,a.memory,a.dma_bytes)
