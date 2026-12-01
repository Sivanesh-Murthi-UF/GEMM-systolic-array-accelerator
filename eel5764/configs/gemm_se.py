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
import json
from pathlib import Path
import m5
from m5.objects import *
p=argparse.ArgumentParser()
p.add_argument('--binary',required=True)
p.add_argument('--n',type=int,choices=[64,128,256],required=True)
p.add_argument('--cache',choices=['low','nominal','high'],required=True)
a=p.parse_args()
sizes={'low':('16KiB','128KiB'),'nominal':('32KiB','256KiB'),'high':('64KiB','512KiB')}
s=System()
s.clk_domain=SrcClockDomain(clock='1GHz',voltage_domain=VoltageDomain())
s.mem_mode='timing'
s.mem_ranges=[AddrRange('512MiB')]
s.cache_line_size=64
s.cpu=RiscvTimingSimpleCPU()
s.membus=SystemXBar()
s.l2bus=L2XBar()
def cache(size,assoc,latency):
 return Cache(size=size,assoc=assoc,tag_latency=latency,data_latency=latency,
              response_latency=latency,mshrs=8,tgts_per_mshr=16)
s.icache=cache('32KiB',2,2)
s.dcache=cache(sizes[a.cache][0],2,2)
s.l2=cache(sizes[a.cache][1],8,20)
s.cpu.icache_port=s.icache.cpu_side
s.cpu.dcache_port=s.dcache.cpu_side
s.icache.mem_side=s.l2bus.cpu_side_ports
s.dcache.mem_side=s.l2bus.cpu_side_ports
s.l2.cpu_side=s.l2bus.mem_side_ports
s.l2.mem_side=s.membus.cpu_side_ports
s.cpu.createInterruptController()
s.system_port=s.membus.cpu_side_ports
s.mem_ctrl=MemCtrl(dram=DDR3_1600_8x8())
s.mem_ctrl.dram.range=s.mem_ranges[0]
s.mem_ctrl.port=s.membus.mem_side_ports
binary=str(Path(a.binary).resolve())
s.workload=SEWorkload.init_compatible(binary)
s.cpu.workload=Process(cmd=[binary,str(a.n)])
s.cpu.createThreads()
s.exit_on_work_items=True
root=Root(full_system=False,system=s)
m5.instantiate()
def expect(cause):
 event=m5.simulate()
 if event.getCause()!=cause: raise RuntimeError(f'Expected {cause}, got {event.getCause()}')
 return event
expect('workbegin')
m5.stats.reset()
begin=m5.curTick()
expect('workend')
end=m5.curTick()
m5.stats.dump()  # First complete stats block is GEMM ROI.
event=expect('exiting with last active thread context')
if event.getCode()!=0: raise RuntimeError(f'Benchmark exit {event.getCode()}')
Path(m5.options.outdir,'roi.json').write_text(json.dumps(dict(
 n=a.n,cache=a.cache,roi_start_tick=begin,roi_end_tick=end,stats_block=0,
 cpu_hz=1e9,verified_exit=True),indent=2))
