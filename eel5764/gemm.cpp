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

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#ifdef GEM5
#include <gem5/m5ops.h>
#endif
int main(int argc,char**argv) {
 int n=argc==2?std::atoi(argv[1]):0;
 if(n!=64 && n!=128 && n!=256) return 2;
 std::vector<int32_t>a(n*n),b(n*n),c(n*n,0);
 for(int i=0;i<n;i++) for(int j=0;j<n;j++) {
  a[i*n+j]=(i+2*j)%7-3; b[i*n+j]=(3*i+j)%5-2;
 }
#ifdef GEM5
 m5_work_begin(0,0);
#endif
 for(int i=0;i<n;i++) for(int j=0;j<n;j++) {
  int32_t sum=0;
  for(int k=0;k<n;k++) sum+=a[i*n+k]*b[k*n+j];
  c[i*n+j]=sum;
 }
#ifdef GEM5
 m5_work_end(0,0);
#endif
 int64_t checksum=0;
 for(int i=0;i<n;i++) for(int j=0;j<n;j++) {
  int64_t ref=0;
  for(int k=n-1;k>=0;k--) ref+=int64_t(a[i*n+k])*b[k*n+j];
  if(ref!=c[i*n+j]) {std::fprintf(stderr,"FAIL %d %d\n",i,j);return 1;}
  checksum+=c[i*n+j];
 }
 std::printf("VERIFY PASS N=%d checksum=%lld\n",n,(long long)checksum);
}
