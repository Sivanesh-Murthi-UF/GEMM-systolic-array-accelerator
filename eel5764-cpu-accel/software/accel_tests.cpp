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
static void require(bool yes,const char *what){if(!yes){std::fprintf(stderr,"TEST FAIL: %s\n",what);std::exit(1);}}
static void good(unsigned n,unsigned seed,unsigned shift=0){
 auto b=buffers(shift);initialize(b,n,seed);
 // Warm C with a distinctive dirty sentinel before DMA writes it. This also
 // makes failure to invalidate an existing CPU copy detectable.
 volatile int32_t *out=b.c;
 for(unsigned k=0;k<n*n;k++)out[k]=0x1234567+seed;
 fence();program(b,n);wr(CTRL,1);wait();
 int64_t sum;require(verify(b,n,sum),"CPU sees exact DMA results");
 require(rd(MACS)==uint64_t(n)*n*n,"MAC counter");
 require(rd(TOTAL)==rd(COMPUTE)+rd(MEMORY),"cycle decomposition");
 unsigned p=unsigned(rd(ARRAY));uint64_t expected=0;
 for(unsigned i=0;i<n;i+=p)for(unsigned j=0;j<n;j+=p)
  expected+=n+(n-i<p?n-i:p)+(n-j<p?n-j:p)-2;
 require(rd(COMPUTE)==expected,"cropped tile compute cycles");
 uint64_t tiles=(n+p-1)/p;
 require(rd(READ)==8*tiles*n*n && rd(WRITE)==4ULL*n*n,"DMA traffic");
}
int main(int argc,char **argv){
 unsigned n=dimension(argc,argv);auto b=buffers();
 require(rd(STATUS)==1,"initial idle");
 program(b,n);require(rd(A_ADDR)==b.pa && rd(B_ADDR)==b.pb && rd(C_ADDR)==b.pc && rd(N)==n,"register roundtrip");
 for(auto bad:{0ULL,257ULL}){
  wr(N,bad);wr(CTRL,1);require((rd(STATUS)&8) && !(rd(STATUS)&2) && rd(ERROR)==3,"invalid dimension");reset();
 }
 program(b,n);wr(A_ADDR,b.pa+1);wr(CTRL,1);require(rd(ERROR)==4,"unaligned address");reset();
 program(b,n);wr(C_ADDR,b.pa);wr(CTRL,1);require(rd(ERROR)==4,"overlap rejection");reset();
 program(b,n);wr(A_ADDR,b.pa+0x100000);wr(CTRL,1);require(rd(ERROR)==4,"arena bounds");reset();
 wr(COMPUTE,123);require(rd(ERROR)==1,"read-only counter protection");reset();
 initialize(b,256);program(b,256);wr(CTRL,1);
 require(rd(STATUS)&2,"start becomes busy");
 wr(CTRL,1);require((rd(STATUS)&(2|8))==(2|8),"start while busy is rejected");
 reset();require(rd(STATUS)==1 && rd(TOTAL)==0,"busy reset drains and clears");
 good(5,1,64);good(17,2,128); // Partial tiles and changing physical addresses.
 good(n,3);good(n,4); // No reset: CPU dirty inputs + dirty/stale C, changed data.
 if(rd(RETRIES)>0)std::printf("RETRY_TEST PASS retries=%llu\n",(unsigned long long)rd(RETRIES));
 std::printf("DEVICE_TESTS PASS N=%u\n",n);return 0;
}
