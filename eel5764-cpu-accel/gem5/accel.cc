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

#include "eel_systolic/accel.hh"
#include <algorithm>
#include <exception>
#include "base/logging.hh"
#include "mem/packet.hh"
#include "mem/request.hh"
#include "sim/se_workload.hh"
#include "sim/system.hh"
namespace gem5 {
EelSystolic::Stats::Stats(statistics::Group *p):statistics::Group(p),
 ADD_STAT(totalCycles,statistics::units::Cycle::get(),"Active accelerator clocks"),
 ADD_STAT(computeCycles,statistics::units::Cycle::get(),"Array clocks including fill/drain"),
 ADD_STAT(memoryStallCycles,statistics::units::Cycle::get(),"All noncompute active clocks"),
 ADD_STAT(readBytes,statistics::units::Byte::get(),"Accepted DMA read payload"),
 ADD_STAT(writeBytes,statistics::units::Byte::get(),"Accepted DMA write payload"),
 ADD_STAT(retries,statistics::units::Count::get(),"Rejected request attempts"),
 ADD_STAT(macs,statistics::units::Count::get(),"Valid-output MACs"),
 ADD_STAT(jobs,statistics::units::Count::get(),"Completed jobs"),
 ADD_STAT(errors,statistics::units::Count::get(),"Device errors") {}
EelSystolic::EelSystolic(const EelSystolicParams &p):BasicPioDevice(p,4096),
 dma(*this),stats(this),requestor(sys->getRequestorId(this)),arraySize(p.array_size),
 requestBytes(p.dma_bytes),event([this]{tick();},name()+".tick") {
 fatal_if(arraySize!=4 && arraySize!=8 && arraySize!=16,"array_size must be 4/8/16");
 fatal_if(requestBytes!=4 && requestBytes!=64,"dma_bytes must be 4/64");
}
Port &EelSystolic::getPort(const std::string &s,PortID id) {
 if(s=="dma")return dma;return BasicPioDevice::getPort(s,id);
}
Addr EelSystolic::allocateBuffers() {
 fatal_if(allocated || busy,"allocateBuffers must be called exactly once before simulation");
 auto *se=dynamic_cast<SEWorkload*>(sys->workload);
 fatal_if(!se,"SE workload required by this experiment harness");
 // RISC-V SE uses 4KiB pages. Allocate through its allocator: no guessed PA,
 // and no overlap with executable/heap/stack allocations.
 arena=se->allocPhysPages(ArenaSize/4096);allocated=true;
 // Arena base is allowed to be zero; reserve a separate initialization sentinel.
 uint8_t bytes[8];for(unsigned i=0;i<8;i++)bytes[i]=arena>>(8*i);
 auto req=std::make_shared<Request>(arena,8,0,requestor);
 Packet pkt(req,MemCmd::WriteReq);pkt.dataStatic(bytes);dma.sendFunctional(&pkt);
 panic_if(pkt.isError(),"Arena descriptor initialization failed");
 return arena;
}
uint64_t EelSystolic::status()const {
 return (busy?2:1)|(done?4:0)|(errorCode?8:0)|(resetting?16:0);
}
void EelSystolic::wake(){if(!event.scheduled())schedule(event,clockEdge(Cycles(1)));}
void EelSystolic::fail(uint64_t code){errorCode=code;stats.errors++;}
Tick EelSystolic::read(PacketPtr pkt) {
 uint64_t off=pkt->getAddr()-pioAddr,value=0;
 if(pkt->getSize()!=8 || off%8){fail(1);pkt->makeResponse();return pioDelay;}
 switch(off){
  case 0x00:break;case 0x08:value=status();break;
  case 0x10:value=aAddr;break;case 0x18:value=bAddr;break;case 0x20:value=cAddr;break;
  case 0x28:value=dimension;break;case 0x30:value=count.compute;break;
  case 0x38:value=count.memory;break;case 0x40:value=count.total;break;
  case 0x48:value=count.read;break;case 0x50:value=count.write;break;
  case 0x58:value=count.retries;break;case 0x60:value=count.macs;break;
  case 0x68:value=errorCode;break;case 0x70:value=arraySize;break;
  default:fail(1);break;
 }
 for(unsigned i=0;i<8;i++)pkt->getPtr<uint8_t>()[i]=value>>(8*i);
 pkt->makeResponse();return pioDelay;
}
Tick EelSystolic::write(PacketPtr pkt) {
 uint64_t off=pkt->getAddr()-pioAddr,value=0;
 if(pkt->getSize()!=8 || off%8){fail(1);pkt->makeResponse();return pioDelay;}
 for(unsigned i=0;i<8;i++)value|=uint64_t(pkt->getConstPtr<uint8_t>()[i])<<(8*i);
 if(off==0 && value==2)reset();
 else if(busy || resetting)fail(2); // Includes start while busy; never corrupt active job.
 else if(off==0){if(value==1)start();else fail(1);}
 else if(off==0x10)aAddr=value;
 else if(off==0x18)bAddr=value;
 else if(off==0x20)cAddr=value;
 else if(off==0x28)dimension=value;
 else fail(1);
 pkt->makeResponse();return pioDelay;
}
bool EelSystolic::addressesValid()const {
 if(!allocated || dimension<1 || dimension>256)return false;
 uint64_t bytes=4*dimension*dimension;
 Addr lo=arena+4096,hi=arena+ArenaSize;
 Addr addr[3]={aAddr,bAddr,cAddr};
 for(auto x:addr)if(x%4 || x<lo || x>hi || bytes>hi-x)return false;
 for(unsigned i=0;i<3;i++)for(unsigned j=i+1;j<3;j++)
  if(addr[i]<addr[j]+bytes && addr[j]<addr[i]+bytes)return false;
 return true;
}
void EelSystolic::start(){
 done=false;errorCode=0;
 if(!addressesValid()){fail(dimension<1 || dimension>256?3:4);return;}
 kernel.begin(dimension,arraySize);count=Counters{};busy=true;wake();
}
void EelSystolic::reset(){
 done=false;errorCode=0;
 if(busy || inFlight || waitingRetry){resetting=true;busy=true;wake();}
 else {count=Counters{};aAddr=bAddr=cAddr=dimension=0;}
 // A rejected packet is ours. Keep it until its owed retry callback; do not
 // issue a fresh request before that callback. Accepted packets must drain.
}
void EelSystolic::issue(){
 panic_if(inFlight || waitingRetry,"Illegal DMA issue");
 if(!pending){
  Addr base=kernel.phase==eel::Kernel::LoadA?aAddr:kernel.phase==eel::Kernel::LoadB?bAddr:cAddr;
  Addr addr=base+4*kernel.matrixOffset();
  unsigned bytes=std::min({requestBytes,4*kernel.rowRemaining(),unsigned(64-addr%64)});
  bool write=kernel.phase==eel::Kernel::Store;
  auto req=std::make_shared<Request>(addr,bytes,0,requestor);
  pending=new Packet(req,write?MemCmd::WriteReq:MemCmd::ReadReq);pending->allocate();
  pendingBytes=bytes;
  if(write)kernel.storeData(pending->getPtr<uint8_t>(),bytes);
 }
 bool write=pending->isWrite();
 // gem5 timing responses are asynchronous. On rejection ownership stays here.
 if(dma.sendTimingReq(pending)){
  if(write){count.write+=pendingBytes;stats.writeBytes+=pendingBytes;}
  else {count.read+=pendingBytes;stats.readBytes+=pendingBytes;}
  pending=nullptr;inFlight=true;
 }else {waitingRetry=true;count.retries++;stats.retries++;}
}
bool EelSystolic::DmaPort::recvTimingResp(PacketPtr pkt){o.response(pkt);return true;}
void EelSystolic::DmaPort::recvReqRetry(){
 panic_if(!o.waitingRetry || !o.pending,"Unexpected DMA retry");
 o.waitingRetry=false;
 if(o.resetting){delete o.pending;o.pending=nullptr;}
 else o.issue();
}
void EelSystolic::response(PacketPtr pkt){
 panic_if(!inFlight,"Unsolicited DMA response");inFlight=false;
 if(!resetting){
  if(pkt->isError()){fail(5);busy=false;}
  else kernel.accept(kernel.phase==eel::Kernel::Store?nullptr:pkt->getConstPtr<uint8_t>(),pkt->getSize());
 }
 delete pkt; // Always accept responses: no response backpressure/retry owed.
}
void EelSystolic::tick(){
 if(!busy)return;
 count.total++;stats.totalCycles++;
 if(resetting){
  count.memory++;stats.memoryStallCycles++;
  if(!inFlight && !waitingRetry){
   delete pending;pending=nullptr;busy=false;resetting=false;
   count=Counters{};aAddr=bAddr=cAddr=dimension=0;
  }
 }else try {
  if(kernel.phase==eel::Kernel::Compute){
   count.compute++;stats.computeCycles++;
   auto useful=kernel.usefulMacsThisCycle();count.macs+=useful;stats.macs+=useful;
   kernel.compute();
  }else {
   count.memory++;stats.memoryStallCycles++;
   if(!inFlight && !waitingRetry){
    if(kernel.index==kernel.length()){
     kernel.transition();
     if(kernel.phase==eel::Kernel::Done){busy=false;done=true;stats.jobs++;}
    }else issue();
   }
  }
 }catch(const std::exception &e){
  warn("%s: job failed: %s",name(),e.what());
  delete pending;pending=nullptr;busy=false;fail(6);
 }
 if(busy)wake();
}
}
