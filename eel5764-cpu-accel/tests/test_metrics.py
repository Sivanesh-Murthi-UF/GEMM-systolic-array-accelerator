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

import unittest,tempfile,pathlib,sys,json,importlib.util
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from metrics import parse,expected,blocks,cache_counts
class MetricsTests(unittest.TestCase):
 def setUp(self):
  temp=ROOT/'validation/tmp';temp.mkdir(parents=True,exist_ok=True)
  self.d=pathlib.Path(tempfile.mkdtemp(dir=temp))
  self.meta=dict(n=5,array=4,memory='nominal',mode='accel',dma_bytes=4,cpu_hz=1e9,accel_hz=1e9,
   verified_exit=True,stats_block=0,roi_start_tick=100,roi_end_tick=1000100)
  e=expected(5,4)
  self.t=dict(mode='accel',verification_cycles=77,setup_cycles=10,wait_cycles=500,completion_cycles=2,poll_reads=12,cache_maintenance_cycles=0,
   compute_cycles=e['compute_cycles'],memory_cycles=200,accel_cycles=e['compute_cycles']+200,
   read_bytes=e['read_bytes'],write_bytes=e['write_bytes'],retries=1,macs=125)
  self.s={'simTicks':1000000,'simFreq':1e12,'system.cpu.numCycles':1000,'simInsts':500,
   'system.mem_ctrl.bytesReadSys':64,'system.mem_ctrl.bytesWrittenSys':0,'system.accel.jobs':1,'system.accel.errors':0}
  for k,v in {'compute_cycles':'computeCycles','memory_cycles':'memoryStallCycles','accel_cycles':'totalCycles','read_bytes':'readBytes','write_bytes':'writeBytes','retries':'retries','macs':'macs'}.items():self.s['system.accel.'+v]=self.t[k]
  for obj in ['icache','dcache','l2']:
   self.s[f'system.{obj}.overallAccesses::total']=20;self.s[f'system.{obj}.overallMisses::total']=2
 def save(self):
  (self.d/'roi.json').write_text(json.dumps(self.meta))
  (self.d/'run.log').write_text('TIMING '+json.dumps(self.t)+'\nVERIFY PASS N=5 checksum=0\nRUN_PASS accel\n')
  (self.d/'stats.txt').write_text('---------- Begin Simulation Statistics ----------\n'+''.join(f'{k} {v}\n' for k,v in self.s.items())+'---------- End Simulation Statistics ----------\n---------- Begin Simulation Statistics ----------\nsystem.cpu.numCycles 999999\n---------- End Simulation Statistics ----------\n')
 def test_valid_roi_and_later_dump_excluded(self):
  self.save();v=parse(self.d);self.assertEqual(v['cpu_cycles'],1000);self.assertEqual(v['readBytes'],400);self.assertEqual(v['writeBytes'],100)
  self.assertEqual(v['marker_and_measurement_cycles'],488);self.assertEqual(v['accel_bound_label'],'memory/controller')
 def test_cpu_record(self):
  self.meta['mode']='cpu';self.t={'mode':'cpu','software_compute_cycles':990,'verification_cycles':77};self.save();v=parse(self.d);self.assertEqual(v['accel_total_cycles'],0)
 def test_missing_stat(self):
  del self.s['system.accel.retries'];self.save()
  with self.assertRaises(ValueError):parse(self.d)
 def test_wrong_formula(self):
  self.t['compute_cycles']+=1;self.save()
  with self.assertRaises(ValueError):parse(self.d)
 def test_counter_mismatch(self):
  self.s['system.accel.totalCycles']+=1;self.save()
  with self.assertRaises(ValueError):parse(self.d)
 def test_bad_duration(self):
  self.meta['roi_end_tick']+=1;self.save()
  with self.assertRaises(ValueError):parse(self.d)
 def test_missing_pass(self):
  self.save();(self.d/'run.log').write_text('FAIL')
  with self.assertRaises(ValueError):parse(self.d)
 def test_error_counter(self):
  self.s['system.accel.errors']=1;self.save()
  with self.assertRaises(ValueError):parse(self.d)
 def test_nonfinite(self):
  self.s['system.cpu.numCycles']=float('nan');self.save()
  with self.assertRaises(ValueError):parse(self.d)
 def test_truncated_dump(self):
  self.save();p=self.d/'stats.txt';p.write_text(p.read_text().replace('---------- End Simulation Statistics ----------','',1))
  with self.assertRaises(ValueError):blocks(p)
 def test_matches_existing_analytical_model(self):
  spec=importlib.util.spec_from_file_location('original_analysis',ROOT/'original_baseline/analysis.py')
  m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  for n in [1,3,5,17,64,128,256]:
   for p in [4,8,16]:
    want=expected(n,p);old=m.model(n,p)
    self.assertEqual(want['compute_cycles'],old['compute_cycles'])
    self.assertEqual(want['read_bytes']+want['write_bytes'],old['assumed_external_bytes'])

 def test_roi_with_suppressed_zero_cache_misses(self):
  del self.s['system.dcache.overallMisses::total']
  self.s['system.dcache.overallHits::total']=self.s['system.dcache.overallAccesses::total']
  self.save();row=parse(self.d)
  self.assertEqual(row['dcache_misses'],0.)
  self.assertEqual(row['dcache_miss_rate'],0.)
  self.assertIn('proven',row['dcache_counter_source'])

class CacheCounterTests(unittest.TestCase):
 def test_suppressed_zero_with_evidence(self):
  a,m,source=cache_counts({'system.dcache.overallAccesses::total':20.,'system.dcache.overallHits::total':20.},'dcache')
  self.assertEqual((a,m),(20.,0.));self.assertIn('proven',source)
 def test_missing_without_evidence_rejected(self):
  with self.assertRaises(ValueError):cache_counts({'system.dcache.overallAccesses::total':20.},'dcache')
 def test_missing_positive_misses_rejected(self):
  with self.assertRaises(ValueError):cache_counts({'system.dcache.overallAccesses::total':20.,'system.dcache.overallHits::total':19.},'dcache')
 def test_nonfinite_misses_not_zero(self):
  with self.assertRaises(ValueError):cache_counts({'system.dcache.overallAccesses::total':20.,'system.dcache.overallHits::total':20.,'system.dcache.overallMisses::total':float('nan')},'dcache')
 def test_inconsistent_totals_rejected(self):
  with self.assertRaises(ValueError):cache_counts({'system.dcache.overallAccesses::total':20.,'system.dcache.overallHits::total':18.,'system.dcache.overallMisses::total':3.},'dcache')
 def test_normal_nonzero_counters(self):
  self.assertEqual(cache_counts({'system.dcache.overallAccesses::total':20.,'system.dcache.overallMisses::total':2.},'dcache')[:2],(20.,2.))

if __name__=='__main__':unittest.main(verbosity=2)
