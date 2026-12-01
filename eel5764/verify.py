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

import json
import math
import csv
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from analysis import blocks, cpu_row, model, pick, sensitivity

BEGIN='---------- Begin Simulation Statistics ----------\n'
END='---------- End Simulation Statistics ----------\n'

class Verification(unittest.TestCase):
    def test_formula(self):
        for n in (64,128,256):
            for p in (4,8,16):
                m=model(n,p)
                self.assertEqual(m['compute_cycles'],(n//p)**2*(n+2*p-2))
                self.assertEqual(m['assumed_external_bytes'],4*(2*n**3//p+n*n))
                self.assertTrue(0<m['pe_utilization']<=1)
                self.assertAlmostEqual(m['compute_GMAC_s'],m['pe_utilization']*p*p)
        self.assertEqual(model(64,4)['compute_cycles'],17920)
        self.assertEqual(model(64,16)['compute_cycles'],1504)

    def test_wavefront_and_values(self):
        # Verification schedule only: skewed input k enters PE(i,j) at t=k+i+j.
        # Includes partial tiles and P>N. Not a hardware timing simulation.
        for n,p in ((1,1),(3,2),(5,4),(3,8),(9,4)):
            a=[[(i+2*k)%7-3 for k in range(n)] for i in range(n)]
            b=[[(3*k+j)%5-2 for j in range(n)] for k in range(n)]
            c=[[0]*n for _ in range(n)]
            total_ticks=total_macs=0
            for ii in range(0,n,p):
                h=min(p,n-ii)
                for jj in range(0,n,p):
                    w=min(p,n-jj); t=0; count=0
                    while count<h*w*n:
                        for i in range(h):
                            for j in range(w):
                                k=t-i-j
                                if 0<=k<n:
                                    c[ii+i][jj+j]+=a[ii+i][k]*b[k][jj+j]
                                    count+=1
                        t+=1
                    total_ticks+=t; total_macs+=count
            ref=[[sum(a[i][k]*b[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
            self.assertEqual(c,ref)
            self.assertEqual(total_macs,n**3)
            self.assertEqual(total_ticks,model(n,p)['compute_cycles'])

    def test_bandwidth(self):
        m=model(64,16)
        low=sensitivity(m,1); high=sensitivity(m,16)
        self.assertGreaterEqual(low['perfect_overlap_seconds'],high['perfect_overlap_seconds'])
        self.assertGreaterEqual(low['no_overlap_seconds'],low['perfect_overlap_seconds'])
        self.assertGreaterEqual(low['perfect_overlap_seconds'],m['compute_seconds'])
        with self.assertRaises(ValueError): sensitivity(m,0)

    def test_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'stats'
            f.write_text(BEGIN+'x 1e3 # scientific\ny nan\n'+END+BEGIN+'x 9999\n'+END)
            self.assertEqual(blocks(f)[0]['x'],1000)
            self.assertEqual(pick(blocks(f)[0],['y','x'])[0],1000)
            f.write_text(BEGIN+'x 2\n')
            with self.assertRaises(ValueError): blocks(f)
            f.write_text(BEGIN+'x 2\nx 3\n'+END)
            with self.assertRaises(ValueError): blocks(f)

    def test_cpu_roi(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'nominal_N64'; f.mkdir()
            (f/'roi.json').write_text(json.dumps(dict(n=64,cache='nominal',
                stats_block=0,verified_exit=True,roi_start_tick=100,roi_end_tick=1100)))
            (f/'run.log').write_text('VERIFY PASS N=64 checksum=0\n')
            text='system.cpu.numCycles 10\nsimInsts 5\nsimTicks 1000\nsimSeconds 0.000000\nsimFreq 1e12\n'
            text+='system.dcache.overallAccesses::total 20\nsystem.dcache.overallMisses::total 2\n'
            text+='system.mem_ctrl.bytesReadSys 64\nsystem.mem_ctrl.bytesWrittenSys 0\n'
            (f/'stats.txt').write_text(BEGIN+text+END+BEGIN+'system.cpu.numCycles 99999\n'+END)
            r=cpu_row(f)
            self.assertEqual(r['cpu_cycles'],10); self.assertEqual(r['ipc'],0.5)
            self.assertEqual(r['cpi'],2); self.assertEqual(r['dcache_miss_rate'],0.1)
            self.assertEqual(r['mem_total_bytes'],64)
            self.assertAlmostEqual(r['roi_seconds'],1e-9)
            self.assertAlmostEqual(r['mem_average_GB_s'],64)
            self.assertAlmostEqual(r['cpu_GMAC_s'],64**3)
            self.assertAlmostEqual(r['ipc']*r['cpi'],1)
            self.assertIsNone(r['l2_miss_rate'])
            self.assertIn('l2_miss_rate',r['missing_fields'])
            (f/'run.log').write_text('FAIL')
            with self.assertRaises(ValueError): cpu_row(f)

    def test_nine_run_csv_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for cache in ('low','nominal','high'):
                for n in (64,128,256):
                    f=root/f'{cache}_N{n}'; f.mkdir()
                    (f/'roi.json').write_text(json.dumps(dict(n=n,cache=cache,
                        stats_block=0,verified_exit=True,roi_start_tick=0,roi_end_tick=1000000)))
                    (f/'run.log').write_text(f'VERIFY PASS N={n} checksum=0\n')
                    text='system.cpu.numCycles 1000\nsimInsts 500\nsimTicks 1000000\nsimFreq 1e12\n'
                    for obj in ('icache','dcache','l2'):
                        text+=f'system.{obj}.overallAccesses::total 20\nsystem.{obj}.overallMisses::total 2\n'
                    text+='system.mem_ctrl.bytesReadSys 64\nsystem.mem_ctrl.bytesWrittenSys 64\n'
                    (f/'stats.txt').write_text(BEGIN+text+END)
            result=subprocess.run([sys.executable,str(Path(__file__).with_name('analysis.py')),
                '--results',str(root)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            for name,count in [('cpu_metrics.csv',9),('systolic_compute.csv',9),
                               ('bandwidth_sensitivity.csv',27),('comparison.csv',27)]:
                with (root/name).open() as stream: data=list(csv.DictReader(stream))
                self.assertEqual(len(data),count)
                if name=='cpu_metrics.csv':
                    self.assertTrue(all(float(r['cpu_speedup_vs_nominal'])==1 for r in data))

if __name__=='__main__': unittest.main(verbosity=2)
