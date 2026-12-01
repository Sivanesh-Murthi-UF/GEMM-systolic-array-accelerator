`timescale 1ns/1ps
`ifndef P
`define P 4
`endif
`ifndef N
`define N 17
`endif
module tb_accelerator;
 localparam P=`P,N=`N;
 localparam A=32'h1000,B=32'h41000,C=32'h81000,WORDS=197632;
 reg clk=0;always #5 clk=~clk;
 reg reset=1,compute_enable=1,cfg_valid=0,cfg_write=0;
 reg [7:0] cfg_addr=0;reg [63:0] cfg_wdata=0;wire cfg_ready;wire [63:0] cfg_rdata;
 wire req_valid,req_write,resp_ready,busy,done,error;
 wire [63:0] req_addr;wire [31:0] req_data;
 reg resp_valid=0,resp_error=0;reg [31:0] resp_data=0;
 reg pending=0;reg [63:0] pending_addr;reg [31:0] pending_data;reg pending_write,pending_error;
 integer delay_count=0,extra_delay=0,cycle_count=0,accepted=0;
 reg inject_error=0;
 wire req_ready=!pending && !resp_valid && cycle_count%7!=2 && cycle_count%11!=4;
 reg [31:0] memory[0:WORDS-1];
 eel_accelerator #(.P(P)) dut(clk,reset,compute_enable,cfg_valid,cfg_write,cfg_addr,cfg_wdata,
  cfg_ready,cfg_rdata,req_valid,req_ready,req_write,req_addr,req_data,
  resp_valid,resp_error,resp_data,resp_ready,busy,done,error);
 reg held=0;reg [96:0] held_request;
 always @(posedge clk)begin
  if(reset)begin pending<=0;resp_valid<=0;resp_error<=0;cycle_count<=0;held<=0;accepted<=0;end
  else begin
   cycle_count<=cycle_count+1;
   if(held && !(cfg_valid && cfg_write && cfg_addr==0 && cfg_wdata==2) && !dut.aborting)begin
    if(!req_valid || {req_write,req_addr,req_data}!==held_request)$fatal(1,"request changed under backpressure");
   end
   held<=req_valid && !req_ready && !(cfg_valid && cfg_write && cfg_addr==0 && cfg_wdata==2) && !dut.aborting;
   held_request<={req_write,req_addr,req_data};
   if(resp_valid && resp_ready)resp_valid<=0;
   if(req_valid && req_ready)begin
    if(pending)$fatal(1,"more than one outstanding request");
    if(req_addr[1:0]!=0 || req_addr>=WORDS*4)$fatal(1,"invalid memory address %h",req_addr);
    pending<=1;pending_addr<=req_addr;pending_data<=req_data;pending_write<=req_write;pending_error<=inject_error;
    delay_count<=1+cycle_count%5+extra_delay;accepted<=accepted+1;
   end
   if(pending)begin
    if(delay_count>0)delay_count<=delay_count-1;
    else begin
     pending<=0;resp_valid<=1;resp_error<=pending_error;
     if(!pending_error)begin
      if(pending_write)begin memory[pending_addr>>2]<=pending_data;resp_data<=0;end
      else resp_data<=memory[pending_addr>>2];
     end
    end
   end
  end
 end
 always @(negedge clk)if(!reset)compute_enable=(cycle_count%13!=5 && cycle_count%13!=6);
 task wr(input [7:0] addr,input [63:0] data);
  begin @(negedge clk);cfg_valid=1;cfg_write=1;cfg_addr=addr;cfg_wdata=data;
   @(negedge clk);cfg_valid=0;cfg_write=0;end
 endtask
 task rd(input [7:0] addr,output [63:0] data);
  begin @(negedge clk);cfg_valid=1;cfg_write=0;cfg_addr=addr;#1;data=cfg_rdata;
   @(negedge clk);cfg_valid=0;end
 endtask
 task require(input bit good,input [511:0] message);
  begin if(!good)$fatal(1,"TEST FAIL: %0s P=%0d N=%0d",message,P,N);end
 endtask
 reg [63:0] s,x,y,z;
 task program_job(input integer dim);
  begin wr(8'h10,A);wr(8'h18,B);wr(8'h20,C);wr(8'h28,dim);end
 endtask
 task wait_idle;
  integer watchdog;
  begin watchdog=0;rd(8'h08,s);
   while(s[1] || s[4])begin rd(8'h08,s);watchdog=watchdog+1;if(watchdog>10000)$fatal(1,"reset drain timeout");end
  end
 endtask
 task wait_complete(input bit expect_error);
  integer watchdog;
  begin watchdog=0;rd(8'h08,s);
   while(!s[2] && !s[3])begin rd(8'h08,s);watchdog=watchdog+1;if(watchdog>20000000)$fatal(1,"job timeout");end
   if(expect_error)require(s[3] && !s[2],"expected error status");
   else require(s[2] && !s[3],"expected successful completion");
  end
 endtask
 function integer av(input integer i,k,seed);av=(i+2*k+seed)%7-3;endfunction
 function integer bv(input integer k,j,seed);bv=(3*k+j+2*seed)%5-2;endfunction
 task initialize(input integer seed);
  integer i,j;
  begin
   for(i=0;i<N;i=i+1)for(j=0;j<N;j=j+1)begin
    memory[(A>>2)+i*N+j]=av(i,j,seed);memory[(B>>2)+i*N+j]=bv(i,j,seed);
    memory[(C>>2)+i*N+j]=32'h1234567+seed;
   end
  end
 endtask
 task check_job(input integer seed);
  integer i,j,k,ti,tj,h,w;
  reg signed [63:0] expected,checksum;
  reg [63:0] clocks,tiles,expected_macs;
  begin
   checksum=0;
   for(i=0;i<N;i=i+1)for(j=0;j<N;j=j+1)begin
    expected=0;for(k=N-1;k>=0;k=k-1)expected=expected+av(i,k,seed)*bv(k,j,seed);
    if($signed(memory[(C>>2)+i*N+j])!==expected)$fatal(1,"GEMM mismatch %0d,%0d got=%0d expected=%0d",i,j,$signed(memory[(C>>2)+i*N+j]),expected);
    checksum=checksum+expected;
   end
   clocks=0;for(ti=0;ti<N;ti=ti+P)for(tj=0;tj<N;tj=tj+P)begin
    h=(N-ti<P)?N-ti:P;w=(N-tj<P)?N-tj:P;clocks=clocks+N+h+w-2;
   end
   tiles=(N+P-1)/P;expected_macs=N;expected_macs=expected_macs*N*N;
   rd(8'h30,x);require(x==clocks,"compute cycles must match gem5 kernel");
   rd(8'h38,y);rd(8'h40,z);require(z==x+y,"total = compute + memory/controller");
   rd(8'h48,x);require(x==8*tiles*N*N,"read payload formula");
   rd(8'h50,x);require(x==4*N*N,"write payload formula");
   rd(8'h60,x);require(x==expected_macs,"useful MAC formula");
   rd(8'h58,x);require(x==0,"RTL ready/valid has no gem5 retry counter");
   $display("JOB_PASS P=%0d N=%0d seed=%0d compute=%0d total=%0d checksum=%0d",P,N,seed,clocks,z,checksum);
  end
 endtask
 reg [4095:0] vcd_path;
 initial if($value$plusargs("VCD=%s",vcd_path))begin $dumpfile(vcd_path);$dumpvars(0,dut);end
 integer count_before;
 initial begin
  repeat(3)@(negedge clk);reset=0;
  rd(8'h08,s);require(s==1,"initial idle");
  program_job(N);rd(8'h10,x);require(x==A,"A address readback");rd(8'h28,x);require(x==N,"N readback");
  wr(8'h28,0);wr(0,1);rd(8'h68,x);require(x==3,"zero dimension");wr(0,2);wait_idle();
  program_job(257);wr(0,1);rd(8'h68,x);require(x==3,"oversize dimension");wr(0,2);wait_idle();
  program_job(N);wr(8'h10,A+1);wr(0,1);rd(8'h68,x);require(x==4,"address alignment");wr(0,2);wait_idle();
  program_job(N);wr(8'h20,A);wr(0,1);rd(8'h68,x);require(x==4,"overlapping buffers");wr(0,2);wait_idle();
  wr(8'h30,123);rd(8'h68,x);require(x==1,"read-only counter");wr(0,2);wait_idle();
  initialize(0);extra_delay=30;program_job(N);wr(0,1);rd(8'h08,s);require(s[1],"start busy");
  wr(0,1);rd(8'h68,x);require(x==2,"start while busy");
  count_before=accepted;wr(0,2);wait_idle();require(!pending && !dut.inflight,"soft reset drained memory");
  require(accepted==count_before,"reset must not issue additional requests");rd(8'h40,x);require(x==0,"reset cleared counters");extra_delay=0;
  initialize(0);program_job(N);wr(0,1);wait_complete(0);check_job(0);
  initialize(1);program_job(N);wr(0,1);wait_complete(0);check_job(1);
  // Error response and accumulator overflow must fail without a result store.
  inject_error=1;program_job(N);wr(0,1);wait_complete(1);rd(8'h68,x);require(x==5,"memory error status");inject_error=0;wr(0,2);wait_idle();
  memory[A>>2]=32'h7fffffff;memory[B>>2]=2;memory[C>>2]=32'h55667788;
  program_job(1);wr(0,1);wait_complete(1);rd(8'h68,x);require(x==6,"int32 overflow status");require(memory[C>>2]==32'h55667788,"overflow must not store C");
  wr(0,2);wait_idle();
  $display("RTL_TOP_PASS P=%0d N=%0d",P,N);$finish;
 end
 initial begin #2000000000;$fatal(1,"global watchdog");end
endmodule
