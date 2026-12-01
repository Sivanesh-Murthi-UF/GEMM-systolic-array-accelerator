// GEMM-systolic-array-accelerator
// Evaluating Systolic-Array Scaling Under Memory-System Constraints
//
// Authors: Swetha Gendlur Nagarajan and Sivanesh Murthi
// University of Florida | EEL 5764 Computer Architecture | Fall 2026
//
// This project studies how array size and memory-system behavior affect
// signed integer matrix multiplication (GEMM). It includes a scalar CPU
// baseline and analytical model, a CPU-controlled gem5 accelerator, and
// a Verilog implementation with self-checking tests and a MAX 10 FPGA
// self-test design.

#include "common.hh"
using namespace eel_sw;
int main(int argc,char **argv){
 unsigned n=dimension(argc,argv);auto b=buffers();initialize(b,n);
 roiBegin();auto begin=cycle();scalar(b,n);auto end=cycle();roiEnd();
 auto v0=cycle();int64_t checksum;if(!verify(b,n,checksum))return 1;auto v1=cycle();
 std::printf("TIMING {\"mode\":\"cpu\",\"software_compute_cycles\":%llu,\"verification_cycles\":%llu}\n",(unsigned long long)(end-begin),(unsigned long long)(v1-v0));
 std::printf("VERIFY PASS N=%u checksum=%lld\n",n,(long long)checksum);return 0;
}
