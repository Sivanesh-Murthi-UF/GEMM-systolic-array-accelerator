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

from m5.params import *
from m5.proxy import Parent
from m5.SimObject import PyBindMethod
from m5.objects.Device import BasicPioDevice
class EelSystolic(BasicPioDevice):
    type = 'EelSystolic'
    cxx_class = 'gem5::EelSystolic'
    cxx_header = 'eel_systolic/accel.hh'
    cxx_exports = [PyBindMethod('allocateBuffers')]
    dma = RequestPort('Coherent DMA requester; connect to L2XBar cpu_side_ports')
    array_size = Param.Unsigned(4, 'Physical array width 4/8/16')
    dma_bytes = Param.Unsigned(4, 'Request payload cap: 4 or 64 bytes')

from m5.objects.ClockedObject import ClockedObject
class EelRetryGate(ClockedObject):
    type = 'EelRetryGate'
    cxx_class = 'gem5::EelRetryGate'
    cxx_header = 'eel_systolic/retry_gate.hh'
    cpu_side = ResponsePort('Test requester side')
    mem_side = RequestPort('Coherent crossbar side')
    every = Param.Unsigned(17, 'Inject rejection once per this many accepted requests')
    delay_cycles = Param.Unsigned(1000, 'Delay before injected request retry')
