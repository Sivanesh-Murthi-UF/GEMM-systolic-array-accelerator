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

#ifndef EEL_COMMON_HH
#define EEL_COMMON_HH
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <initializer_list>
#ifdef GEM5
#include <gem5/m5ops.h>
#endif
namespace eel_sw {
constexpr uintptr_t VBUF=0x40000000ULL,VREG=0x50000000ULL;
constexpr unsigned AO=0x1000,BO=0x41000,CO=0x81000;
enum Reg {CTRL=0,STATUS=8,A_ADDR=0x10,B_ADDR=0x18,C_ADDR=0x20,N=0x28,
 COMPUTE=0x30,MEMORY=0x38,TOTAL=0x40,READ=0x48,WRITE=0x50,RETRIES=0x58,MACS=0x60,ERROR=0x68,ARRAY=0x70};
inline void fence(){
#ifdef __riscv
 asm volatile("fence rw,rw" ::: "memory");
#else
 asm volatile("" ::: "memory");
#endif
}
inline uint64_t cycle(){
#ifdef __riscv
 uint64_t v;asm volatile("rdcycle %0":"=r"(v)::"memory");return v;
#else
 return 0;
#endif
}
inline void roiBegin(){
#ifdef GEM5
 m5_work_begin(0,0);
#endif
}
inline void roiEnd(){
#ifdef GEM5
 m5_work_end(0,0);
#endif
}
inline void wr(unsigned reg,uint64_t v){*reinterpret_cast<volatile uint64_t*>(VREG+reg)=v;}
inline uint64_t rd(unsigned reg){return *reinterpret_cast<volatile uint64_t*>(VREG+reg);}
struct Buffers {
 int32_t *a,*b,*c;uint64_t pa,pb,pc;
};
inline Buffers buffers(unsigned shift=0){
#ifdef GEM5
 uint64_t base=*reinterpret_cast<volatile uint64_t*>(VBUF);
 return {reinterpret_cast<int32_t*>(VBUF+AO+shift),reinterpret_cast<int32_t*>(VBUF+BO+shift),
         reinterpret_cast<int32_t*>(VBUF+CO+shift),base+AO+shift,base+BO+shift,base+CO+shift};
#else
 static int32_t a[256*256+64],b[256*256+64],c[256*256+64];
 return {a+shift/4,b+shift/4,c+shift/4,0,0,0};
#endif
}
inline int32_t av(unsigned i,unsigned k,unsigned seed=0){return int((i+2*k+seed)%7)-3;}
inline int32_t bv(unsigned k,unsigned j,unsigned seed=0){return int((3*k+j+2*seed)%5)-2;}
inline void initialize(Buffers b,unsigned n,unsigned seed=0){
 // Volatile stores ensure the CPU actually writes buffers and dirties cache lines.
 volatile int32_t *aa=b.a,*bb=b.b,*cc=b.c;
 for(unsigned i=0;i<n;i++)for(unsigned j=0;j<n;j++){
  aa[i*n+j]=av(i,j,seed);bb[i*n+j]=bv(i,j,seed);cc[i*n+j]=0;
 }
 fence();
}
inline void scalar(Buffers b,unsigned n){
 for(unsigned i=0;i<n;i++)for(unsigned j=0;j<n;j++){
  int32_t sum=0;for(unsigned k=0;k<n;k++)sum+=b.a[i*n+k]*b.b[k*n+j];b.c[i*n+j]=sum;
 }
}
inline bool verify(Buffers b,unsigned n,int64_t &checksum){
 checksum=0;fence();
 volatile int32_t *cc=b.c;
 for(unsigned i=0;i<n;i++)for(unsigned j=0;j<n;j++){
  int64_t ref=0;for(unsigned k=n;k-->0;)ref+=int64_t(b.a[i*n+k])*b.b[k*n+j];
  if(ref!=cc[i*n+j]){std::fprintf(stderr,"FAIL at %u,%u got %d expected %lld\n",i,j,int(cc[i*n+j]),(long long)ref);return false;}
  checksum+=cc[i*n+j];
 }
 return true;
}
inline void program(Buffers b,unsigned n){wr(A_ADDR,b.pa);wr(B_ADDR,b.pb);wr(C_ADDR,b.pc);wr(N,n);fence();}
inline uint64_t wait(){
 uint64_t polls=0;
 while(++polls<100000000ULL){
  auto s=rd(STATUS);
  if(s&8){std::fprintf(stderr,"DEVICE ERROR %llu status %llu\n",(unsigned long long)rd(ERROR),(unsigned long long)s);std::exit(1);}
  if(s&4){fence();return polls;}
 }
 std::fprintf(stderr,"Polling timeout\n");std::exit(1);
}
inline void reset(){
 wr(CTRL,2);fence();
 for(unsigned k=0;k<10000000;k++)if(!(rd(STATUS)&(2|16)))return;
 std::fprintf(stderr,"Reset drain timeout\n");std::exit(1);
}
inline unsigned dimension(int argc,char **argv){
 unsigned n=argc==2?unsigned(std::strtoul(argv[1],nullptr,10)):0;
 if(n<1 || n>256){std::fprintf(stderr,"Usage: executable N (1..256)\n");std::exit(2);}return n;
}
}
#endif
