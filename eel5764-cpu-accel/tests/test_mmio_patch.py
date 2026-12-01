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

import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from fix_riscv_se_mmio import patched,OLD,NEW
class MmioPatchTests(unittest.TestCase):
 def test_only_known_block_changes(self):
  source='// prefix\n'+OLD+'\n// suffix'
  result,changed=patched(source)
  self.assertTrue(changed);self.assertEqual(result,'// prefix\n'+NEW+'\n// suffix')
  self.assertIn('EmulationPageTable::Uncacheable',result)
  self.assertIn('Request::UNCACHEABLE | Request::STRICT_ORDER',result)
 def test_idempotent(self):
  self.assertEqual(patched(NEW),(NEW,False))
 def test_unknown_source_rejected(self):
  with self.assertRaises(ValueError):patched('different source')
 def test_ambiguous_source_rejected(self):
  with self.assertRaises(ValueError):patched(OLD+'\n'+OLD)

class MmioPatchFormattingTests(unittest.TestCase):
 def test_user_extra_blank_line(self):
  source=OLD.replace('req->setPaddr(paddr);\n        return', 'req->setPaddr(paddr);\n\n        return')
  self.assertEqual(patched(source),(NEW,True))
 def test_crlf_and_tabs(self):
  source=OLD.replace('        ','\t').replace('\n','\r\n')
  self.assertEqual(patched(source),(NEW,True))
