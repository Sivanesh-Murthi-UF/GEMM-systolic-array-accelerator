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
 if(rd(STATUS)!=1){std::fprintf(stderr,"Unexpected initial status\n");return 1;}
 roiBegin();auto t0=cycle();program(b,n);auto t1=cycle();
 wr(CTRL,1);auto polls=wait();auto t2=cycle();fence();auto t3=cycle();roiEnd();
 // Read counters after the timed region, so instrumentation is excluded.
 uint64_t comp=rd(COMPUTE),mem=rd(MEMORY),total=rd(TOTAL),reads=rd(READ),writes=rd(WRITE),retries=rd(RETRIES),macs=rd(MACS);
 auto v0=cycle();int64_t checksum;if(!verify(b,n,checksum))return 1;auto v1=cycle();
 std::printf("TIMING {\"mode\":\"accel\",\"setup_cycles\":%llu,\"wait_cycles\":%llu,\"completion_cycles\":%llu,\"poll_reads\":%llu,\"cache_maintenance_cycles\":0,\"compute_cycles\":%llu,\"memory_cycles\":%llu,\"accel_cycles\":%llu,\"read_bytes\":%llu,\"write_bytes\":%llu,\"retries\":%llu,\"macs\":%llu,\"verification_cycles\":%llu}\n",
 (unsigned long long)(t1-t0),(unsigned long long)(t2-t1),(unsigned long long)(t3-t2),(unsigned long long)polls,
 (unsigned long long)comp,(unsigned long long)mem,(unsigned long long)total,(unsigned long long)reads,(unsigned long long)writes,(unsigned long long)retries,(unsigned long long)macs,(unsigned long long)(v1-v0));
 std::printf("VERIFY PASS N=%u checksum=%lld\n",n,(long long)checksum);return 0;
}
