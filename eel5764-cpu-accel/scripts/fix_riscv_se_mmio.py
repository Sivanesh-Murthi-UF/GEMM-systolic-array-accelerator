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
import re
from pathlib import Path

MARKER = '// EEL_SE_MMIO_FLAGS_V1'
OLD = """        if (!p->pTable->translate(vaddr, paddr))
            return std::make_shared<GenericPageTableFault>(req->getVaddr());

        req->setPaddr(paddr);
        return NoFault;"""
NEW = """        if (!p->pTable->translate(vaddr, paddr))
            return std::make_shared<GenericPageTableFault>(req->getVaddr());

        // EEL_SE_MMIO_FLAGS_V1
        // Process.map(..., cacheable=false) stores this mapping flag, but
        // address-only SE translation above does not copy it into Request.
        const auto *entry = p->pTable->lookup(vaddr);
        if (entry && (entry->flags & EmulationPageTable::Uncacheable)) {
            req->setFlags(Request::UNCACHEABLE | Request::STRICT_ORDER);
        }
        req->setPaddr(paddr);
        return NoFault;"""

def patched(text):
    if MARKER in text:
        if NEW not in text:
            raise ValueError('Patch marker exists but expected patched block differs; inspect manually')
        return text, False
    # Match the same code tokens while allowing spaces, tabs, CRLF and blank
    # lines to differ. The user's 25.1 source has an extra blank line between
    # setPaddr and return. Do not match unrelated code or multiple blocks.
    pattern = r'(?m)^[ \t]*' + r'\s+'.join(re.escape(token) for token in OLD.strip().split())
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise ValueError('Expected exactly one known RISC-V SE translation block; no file changed. Send src/arch/riscv/tlb.cc for review.')
    match = matches[0]
    return text[:match.start()] + NEW + text[match.end():], True

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gem5', default='/mnt/gem5disk/gem5-files/gem5')
    p.add_argument('--check', action='store_true', help='Check applicability without writing')
    a=p.parse_args()
    source=Path(a.gem5).resolve()/'src/arch/riscv/tlb.cc'
    original=source.read_bytes()
    text=original.decode('utf-8')
    replacement, changed=patched(text)
    if not changed:
        print('MMIO mapping patch already applied:', source)
        return
    if a.check:
        print('MMIO mapping patch is applicable:', source)
        return
    backup=source.with_name('tlb.cc.eel-se-mmio.bak')
    if backup.exists() and backup.read_bytes()!=original:
        raise SystemExit('Different backup already exists; inspect it before applying: '+str(backup))
    if not backup.exists(): backup.write_bytes(original)
    source.write_bytes(replacement.encode('utf-8'))
    print('Patched:',source)
    print('Original preserved:',backup)
    print('Rebuild: scons build/RISCV/gem5.opt -j1 --linker=lld')
if __name__=='__main__':main()
