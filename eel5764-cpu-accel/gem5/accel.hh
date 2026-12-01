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

#ifndef EEL_ACCEL_HH
#define EEL_ACCEL_HH
#include "base/statistics.hh"
#include "dev/io_device.hh"
#include "mem/port.hh"
#include "params/EelSystolic.hh"
#include "sim/eventq.hh"
#include "eel_systolic/kernel.hh"
namespace gem5 {
class EelSystolic : public BasicPioDevice {
 class DmaPort : public RequestPort {
  EelSystolic &o;
  bool recvTimingResp(PacketPtr) override;
  void recvReqRetry() override;
 public:
  DmaPort(EelSystolic &o):RequestPort(o.name()+".dma",&o),o(o){}
 } dma;
 struct Stats : statistics::Group {
  statistics::Scalar totalCycles,computeCycles,memoryStallCycles,readBytes,writeBytes,retries,macs,jobs,errors;
  Stats(statistics::Group*);
 } stats;
 struct Counters {uint64_t total=0,compute=0,memory=0,read=0,write=0,retries=0,macs=0;} count;
 eel::Kernel kernel;
 RequestorID requestor;
 unsigned arraySize,requestBytes;
 Addr arena=0;
 bool allocated=false;
 static constexpr unsigned ArenaSize=0x100000;
 Addr aAddr=0,bAddr=0,cAddr=0;
 uint64_t dimension=0,errorCode=0;
 bool busy=false,done=false,resetting=false,inFlight=false,waitingRetry=false;
 PacketPtr pending=nullptr;
 unsigned pendingBytes=0;
 EventFunctionWrapper event;
 Tick read(PacketPtr) override;
 Tick write(PacketPtr) override;
 void tick();void issue();void response(PacketPtr);void start();void reset();
 void fail(uint64_t code);void wake();
 bool addressesValid() const;
 uint64_t status() const;
 public:
 EelSystolic(const EelSystolicParams&);
 Port &getPort(const std::string&,PortID id=InvalidPortID) override;
 Addr allocateBuffers();
};
}
#endif
