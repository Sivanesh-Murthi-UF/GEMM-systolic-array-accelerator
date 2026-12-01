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

#ifndef EEL_KERNEL_HH
#define EEL_KERNEL_HH
// Portable arithmetic/schedule kernel. No gem5 dependencies.
#include <algorithm>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>
namespace eel {
struct Kernel {
 enum Phase { LoadA,LoadB,Compute,Store,Done } phase=Done;
 unsigned n=0,p=0,ti=0,tj=0,h=0,w=0,index=0,step=0;
 std::vector<int32_t> a,b,ar,br;
 std::vector<int32_t> acc;
 void begin(unsigned nn,unsigned pp) {
  if(nn<1 || nn>256 || (pp!=4 && pp!=8 && pp!=16))
   throw std::invalid_argument("invalid dimensions");
  n=nn;p=pp;ti=tj=0;tile();
 }
 void tile() {
  h=std::min(p,n-ti);w=std::min(p,n-tj);index=step=0;phase=LoadA;
  a.assign(h*n,0);b.assign(n*w,0);ar.assign(h*w,0);br.assign(h*w,0);acc.assign(h*w,0);
 }
 unsigned length() const {return phase==LoadA?h*n:phase==LoadB?n*w:h*w;}
 unsigned rowRemaining() const {return phase==LoadA?n-index%n:w-index%w;}
 unsigned matrixOffset() const {
  if(phase==LoadA)return (ti+index/n)*n+index%n;
  if(phase==LoadB)return (index/w)*n+tj+index%w;
  return (ti+index/w)*n+tj+index%w;
 }
 void accept(const uint8_t *data,unsigned bytes) {
  if(bytes%4 || index+bytes/4>length())throw std::runtime_error("invalid DMA length");
  if(phase!=Store)for(unsigned q=0;q<bytes/4;q++) {
   uint32_t u=0;for(unsigned z=0;z<4;z++)u|=uint32_t(data[4*q+z])<<(8*z);
   // Explicit two's complement conversion, independent of host endianness.
   int64_t s=u<0x80000000U?int64_t(u):int64_t(u)-0x100000000LL;
   (phase==LoadA?a:b)[index+q]=int32_t(s);
  }
  index+=bytes/4;
 }
 void storeData(uint8_t *data,unsigned bytes) const {
  for(unsigned q=0;q<bytes/4;q++) {
   int64_t v=acc[index+q];
   if(v<std::numeric_limits<int32_t>::min() || v>std::numeric_limits<int32_t>::max())
    throw std::overflow_error("int32 output overflow");
   uint32_t u=uint32_t(v);for(unsigned z=0;z<4;z++)data[4*q+z]=u>>(8*z);
  }
 }
 void transition() {
  index=0;
  if(phase==LoadA)phase=LoadB;
  else if(phase==LoadB)phase=Compute;
  else if(phase==Store) {
   tj+=p;if(tj>=n){tj=0;ti+=p;}
   if(ti>=n)phase=Done;else tile();
  }else throw std::runtime_error("invalid phase transition");
 }
 unsigned computeLimit() const {return n+h+w-2;}
 unsigned usefulMacsThisCycle() const {
  unsigned count=0;
  for(unsigned i=0;i<h;i++)for(unsigned j=0;j<w;j++) {
   int k=int(step)-int(i)-int(j);if(k>=0 && k<int(n))count++;
  }
  return count;
 }
 void compute() {
  auto na=ar,nb=br;
  for(unsigned i=0;i<h;i++)for(unsigned j=0;j<w;j++) {
   int ka=int(step)-int(i),kb=int(step)-int(j);
   int32_t x=j?ar[i*w+j-1]:((ka>=0 && ka<int(n))?a[i*n+ka]:0);
   int32_t y=i?br[(i-1)*w+j]:((kb>=0 && kb<int(n))?b[kb*w+j]:0);
   na[i*w+j]=x;nb[i*w+j]=y;
   int64_t product=int64_t(x)*int64_t(y),v=acc[i*w+j];
   int64_t sum=v+product;
   if(sum<std::numeric_limits<int32_t>::min() || sum>std::numeric_limits<int32_t>::max())
    throw std::overflow_error("int32 accumulator overflow");
   acc[i*w+j]=int32_t(sum);
  }
  ar.swap(na);br.swap(nb);
  if(++step==computeLimit()){phase=Store;index=0;}
 }
};
}
#endif
