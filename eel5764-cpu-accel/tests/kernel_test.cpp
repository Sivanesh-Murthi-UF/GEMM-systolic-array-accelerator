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

#include "../gem5/kernel.hh"
#include "../software/common.hh"
#include <iostream>
#include <random>
#include <cassert>
#include <cstring>
static void require(bool good,const char *msg){if(!good)throw std::runtime_error(msg);}
static void one(unsigned n,unsigned p,unsigned burst,unsigned seed){
 eel::Kernel k;k.begin(n,p);
 std::mt19937 rng(seed);std::vector<int32_t>a(n*n),b(n*n),c(n*n,0x1234567);
 for(auto &x:a)x=int(rng()%15)-7;for(auto &x:b)x=int(rng()%13)-6;
 uint64_t compute=0,macs=0,read=0,write=0;
 while(k.phase!=eel::Kernel::Done){
  if(k.phase==eel::Kernel::Compute){macs+=k.usefulMacsThisCycle();k.compute();compute++;continue;}
  if(k.index==k.length()){k.transition();continue;}
  unsigned offset=k.matrixOffset();
  // Deliberately non-cache-line-aligned row starts, but 4-byte aligned words.
  unsigned addr=28+4*offset;
  unsigned bytes=std::min({burst,4*k.rowRemaining(),unsigned(64-addr%64)});
  uint8_t data[64];
  if(k.phase==eel::Kernel::Store){
   k.storeData(data,bytes);
   for(unsigned q=0;q<bytes/4;q++){
    uint32_t u=0;for(unsigned z=0;z<4;z++)u|=uint32_t(data[4*q+z])<<(8*z);
    int64_t v=u<0x80000000U?int64_t(u):int64_t(u)-0x100000000LL;c[offset+q]=int32_t(v);
   }
   write+=bytes;
  }else{
   auto &source=k.phase==eel::Kernel::LoadA?a:b;
   for(unsigned q=0;q<bytes/4;q++){
    uint32_t u=uint32_t(source[offset+q]);for(unsigned z=0;z<4;z++)data[4*q+z]=u>>(8*z);
   }
   read+=bytes;
  }
  k.accept(data,bytes);
 }
 for(unsigned i=0;i<n;i++)for(unsigned j=0;j<n;j++){
  int64_t ref=0;for(unsigned q=0;q<n;q++)ref+=int64_t(a[i*n+q])*b[q*n+j];
  require(c[i*n+j]==ref,"kernel GEMM mismatch");
 }
 uint64_t expected=0;
 for(unsigned i=0;i<n;i+=p)for(unsigned j=0;j<n;j+=p)expected+=n+std::min(p,n-i)+std::min(p,n-j)-2;
 require(compute==expected && macs==uint64_t(n)*n*n,"cycle/MAC mismatch");
 unsigned tiles=(n+p-1)/p;
 require(read==8ULL*tiles*n*n && write==4ULL*n*n,"payload traffic mismatch");
}
int main(){
 try {
  for(unsigned n:{1,3,5,17,64,128,256})for(unsigned p:{4,8,16})for(unsigned d:{4,64})one(n,p,d,n+p+d);
  eel::Kernel k;k.begin(1,4);k.a[0]=2147483647;k.b[0]=2;k.phase=eel::Kernel::Compute;
  bool overflow=false;try{k.compute();}catch(const std::overflow_error&){overflow=true;}
  require(overflow,"overflow detection failed");
  std::cout<<"KERNEL_TESTS PASS 42 GEMMs + overflow detection\n";
 }catch(const std::exception &e){std::cerr<<e.what()<<"\n";return 1;}
}
