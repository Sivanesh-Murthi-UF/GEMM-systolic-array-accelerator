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

#include "eel_systolic/retry_gate.hh"
#include "base/logging.hh"
namespace gem5 {
EelRetryGate::EelRetryGate(const EelRetryGateParams &p):ClockedObject(p),up(*this),down(*this),
 every(p.every),delay(p.delay_cycles),retryEvent([this]{retry();},name()+".retry") {
 fatal_if(!every || !delay,"Retry gate parameters must be positive");
}
Port &EelRetryGate::getPort(const std::string &s,PortID id){
 if(s=="cpu_side")return up;if(s=="mem_side")return down;return ClockedObject::getPort(s,id);
}
void EelRetryGate::init(){ClockedObject::init();up.sendRangeChange();}
void EelRetryGate::retry(){panic_if(!waiting,"Unexpected injected retry");waiting=false;up.sendRetryReq();}
bool EelRetryGate::Up::recvTimingReq(PacketPtr pkt){
 panic_if(o.waiting,"Upstream sent before retry");
 if(!o.injected && o.accepted%o.every==0){
  o.injected=true;o.waiting=true;o.schedule(o.retryEvent,o.clockEdge(Cycles(o.delay)));return false;
 }
 if(!o.down.sendTimingReq(pkt)){o.waiting=true;return false;}
 o.accepted++;o.injected=false;return true;
}
Tick EelRetryGate::Up::recvAtomic(PacketPtr pkt){return o.down.sendAtomic(pkt);}
void EelRetryGate::Up::recvFunctional(PacketPtr pkt){o.down.sendFunctional(pkt);}
void EelRetryGate::Up::recvRespRetry(){o.down.sendRetryResp();}
AddrRangeList EelRetryGate::Up::getAddrRanges()const{return o.down.getAddrRanges();}
bool EelRetryGate::Down::recvTimingResp(PacketPtr pkt){return o.up.sendTimingResp(pkt);}
void EelRetryGate::Down::recvReqRetry(){o.retry();}
void EelRetryGate::Down::recvRangeChange(){o.up.sendRangeChange();}
}
