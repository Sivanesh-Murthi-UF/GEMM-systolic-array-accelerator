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

import json,math,pathlib

def blocks(path):
 result=[];current=None
 for line in pathlib.Path(path).read_text().splitlines():
  if 'Begin Simulation Statistics' in line:
   if current is not None:raise ValueError('Nested stats block')
   current={}
  elif 'End Simulation Statistics' in line:
   if current is None:raise ValueError('Unexpected stats end')
   result.append(current);current=None
  elif current is not None:
   words=line.split('#',1)[0].split()
   if len(words)>=2:
    try:v=float(words[1])
    except ValueError:continue
    if words[0] in current:raise ValueError('Duplicate statistic')
    current[words[0]]=v
 if current is not None or not result:raise ValueError('Truncated or absent stats')
 return result

def expected(n,p):
 cycles=sum(n+min(p,n-i)+min(p,n-j)-2 for i in range(0,n,p) for j in range(0,n,p))
 tiles=(n+p-1)//p
 return dict(compute_cycles=cycles,read_bytes=8*tiles*n*n,write_bytes=4*n*n,macs=n**3)

def cache_counts(stats,obj):
 """Recover a suppressed zero miss total only with independent hit evidence.

 gem5 25.1 cache aggregate vectors use nozero/nonan. Never turn an
 arbitrary missing or nonfinite counter into zero.
 """
 prefix=f'system.{obj}.'
 def value(name):
  key=prefix+name+'::total'
  if key not in stats:raise ValueError('Missing cache statistic '+key)
  v=stats[key]
  if not math.isfinite(v) or v<0 or v!=int(v):raise ValueError('Invalid cache count '+key)
  return v
 accesses=value('overallAccesses')
 miss_key=prefix+'overallMisses::total'
 hit_key=prefix+'overallHits::total'
 if miss_key in stats:
  misses=value('overallMisses');source='reported_accesses_and_misses'
 else:
  if hit_key not in stats:
   raise ValueError('Missing '+miss_key+'; cannot establish suppressed zero without '+hit_key)
  hits=value('overallHits')
  if hits!=accesses:
   raise ValueError('Missing '+miss_key+' but accesses != hits; refusing to assume zero')
  misses=0.;source='zero_misses_proven_by_accesses_equals_hits'
 if misses>accesses:raise ValueError('Cache misses exceed accesses for '+obj)
 if hit_key in stats and value('overallHits')+misses!=accesses:
  raise ValueError('Cache accesses != hits + misses for '+obj)
 return accesses,misses,source

def parse(directory):
 d=pathlib.Path(directory);meta=json.loads((d/'roi.json').read_text());log=(d/'run.log').read_text()
 if not meta['verified_exit'] or meta['stats_block']!=0:raise ValueError('Unverified ROI')
 if f"VERIFY PASS N={meta['n']} " not in log or 'RUN_PASS' not in log:raise ValueError('Missing pass marker')
 timing=[json.loads(x[len('TIMING '):])for x in log.splitlines() if x.startswith('TIMING ')]
 if len(timing)!=1:raise ValueError('Expected exactly one timing record')
 t=timing[0]
 if t['mode']!=meta['mode']:raise ValueError('Timing mode mismatch')
 st=blocks(d/'stats.txt')[0]
 def get(name):
  if name not in st or not math.isfinite(st[name]):raise ValueError('Missing/nonfinite '+name)
  return st[name]
 ticks=get('simTicks');freq=get('simFreq');cycles=get('system.cpu.numCycles')
 if ticks!=meta['roi_end_tick']-meta['roi_start_tick'] or min(ticks,freq,cycles)<=0:raise ValueError('Invalid ROI duration')
 seconds=ticks/freq
 if abs(seconds-cycles/meta['cpu_hz'])>2/meta['cpu_hz']:raise ValueError('Unexpected CPU/ROI clock relationship')
 row=dict(n=meta['n'],array=meta['array'],memory=meta['memory'],mode=meta['mode'],dma_bytes=meta['dma_bytes'],
  cpu_cycles=cycles,end_to_end_cycles=cycles,end_to_end_seconds=seconds,
  verification_cycles=t['verification_cycles'],setup_cycles=0,wait_cycles=0,completion_cycles=0,cache_maintenance_cycles=0,poll_reads=0,
  marker_and_measurement_cycles=0,accel_total_cycles=0,compute_cycles=0,memory_stall_cycles=0,
  readBytes=0,writeBytes=0,retries=0,pe_compute_utilization=0,pe_end_to_end_utilization=0,
  achieved_DMA_GB_s=0,throughput_GOPS=2*meta['n']**3/seconds/1e9,
  accel_bound_label='not_applicable',cpu_and_offload_overhead_share=0)
 # These CPU/cache/controller counters remain separate from DMA payload bytes.
 for output,key in [('instructions','simInsts'),('controller_read_bytes','system.mem_ctrl.bytesReadSys'),('controller_write_bytes','system.mem_ctrl.bytesWrittenSys')]:row[output]=get(key)
 row['ipc']=row['instructions']/cycles;row['cpi']=cycles/row['instructions']
 for obj in ['icache','dcache','l2']:
  accesses,misses,source=cache_counts(st,obj)
  row[obj+'_counter_source']=source
  row[obj+'_accesses']=accesses;row[obj+'_misses']=misses;row[obj+'_miss_rate']=misses/accesses if accesses else 0
 if meta['mode']=='accel':
  exp=expected(meta['n'],meta['array'])
  for key in exp:
   if t[key]!=exp[key]:raise ValueError(f'Formula mismatch {key}: {t[key]} != {exp[key]}')
  stat_map={'compute_cycles':'computeCycles','memory_cycles':'memoryStallCycles','accel_cycles':'totalCycles',
   'read_bytes':'readBytes','write_bytes':'writeBytes','retries':'retries','macs':'macs'}
  for key,stat in stat_map.items():
   if t[key]!=get('system.accel.'+stat):raise ValueError('MMIO/stat mismatch: '+key)
  if t['accel_cycles']!=t['compute_cycles']+t['memory_cycles']:raise ValueError('Cycle decomposition mismatch')
  if get('system.accel.jobs')!=1 or get('system.accel.errors')!=0:raise ValueError('Unexpected job/error count')
  for key in ['setup_cycles','wait_cycles','completion_cycles','cache_maintenance_cycles','poll_reads']:row[key]=t[key]
  remainder=cycles-sum(t[x] for x in ['setup_cycles','wait_cycles','completion_cycles'])
  if remainder<0:raise ValueError('Measured phases exceed ROI')
  row.update(marker_and_measurement_cycles=remainder,accel_total_cycles=t['accel_cycles'],compute_cycles=t['compute_cycles'],memory_stall_cycles=t['memory_cycles'],
   readBytes=t['read_bytes'],writeBytes=t['write_bytes'],retries=t['retries'],
   pe_compute_utilization=t['macs']/(meta['array']**2*t['compute_cycles']),
   pe_end_to_end_utilization=t['macs']/(meta['array']**2*cycles),
   achieved_DMA_GB_s=(t['read_bytes']+t['write_bytes'])/(t['accel_cycles']/meta['accel_hz'])/1e9,
   accel_bound_label='memory/controller' if t['memory_cycles']>=t['compute_cycles'] else 'compute',
   cpu_and_offload_overhead_share=(seconds-t['accel_cycles']/meta['accel_hz'])/seconds)
  if row['cpu_and_offload_overhead_share']<0:raise ValueError('Accelerator longer than ROI')
 return row
