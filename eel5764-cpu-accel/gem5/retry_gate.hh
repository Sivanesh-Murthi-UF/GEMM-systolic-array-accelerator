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

#ifndef EEL_RETRY_GATE_HH
#define EEL_RETRY_GATE_HH
// Test-only, non-caching forwarding gate. Never buffers/owns a rejected request.
#include "mem/port.hh"
#include "sim/clocked_object.hh"
#include "sim/eventq.hh"
#include "params/EelRetryGate.hh"
namespace gem5 {
class EelRetryGate: public ClockedObject {
 class Up:public ResponsePort {
  EelRetryGate &o;
  bool recvTimingReq(PacketPtr) override;
  Tick recvAtomic(PacketPtr) override;
  void recvFunctional(PacketPtr) override;
  void recvRespRetry() override;
  AddrRangeList getAddrRanges() const override;
 public:Up(EelRetryGate &o):ResponsePort(o.name()+".cpu_side",&o),o(o){}
 } up;
 class Down:public RequestPort {
  EelRetryGate &o;
  bool recvTimingResp(PacketPtr) override;
  void recvReqRetry() override;
  void recvRangeChange() override;
 public:Down(EelRetryGate &o):RequestPort(o.name()+".mem_side",&o),o(o){}
 } down;
 unsigned every,delay;
 uint64_t accepted=0;
 bool injected=false,waiting=false;
 EventFunctionWrapper retryEvent;
 void retry();
public:
 EelRetryGate(const EelRetryGateParams&);
 Port &getPort(const std::string&,PortID id=InvalidPortID) override;
 void init() override;
};
}
#endif
