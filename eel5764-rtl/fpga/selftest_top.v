// Small autonomous hardware arithmetic self-test. No board pins guessed.
// Top ports: clk; synchronous active-high reset; sticky pass/fail/done.
// P=4 is the initial MAX 10 target. Full-size tile buffers remain instantiated.
module eel_fpga_selftest #(parameter P=4,MAX_N=256)(
 input wire clk,reset,
 output reg pass,fail,
 output wire done,busy);
 localparam INIT=0,CONFIG=1,WAIT=2,CHECK_COMPUTE=3,CHECK_READ=4,CHECK_WRITE=5,CHECK_MAC=6,CHECK_C=7,FINISH=8,CHECK_TOTAL=9;
 reg [3:0] state;
 reg [7:0] init_index,check_index,config_index;
 reg [31:0] memory[0:47];
 wire dut_reset=reset || state==INIT;
 reg cfg_valid,cfg_write;reg [7:0] cfg_addr;reg [63:0] cfg_wdata;
 wire cfg_ready;wire [63:0] cfg_rdata;
 wire req_valid,req_write,resp_ready,dut_busy,dut_done,dut_error;
 wire [63:0] req_addr;wire [31:0] req_wdata;
 reg pending,resp_valid,resp_error,pending_write;reg [63:0] pending_addr;reg [31:0] pending_data,resp_data;
 wire req_ready=!pending && !resp_valid && state!=INIT;
 assign done=state==FINISH;assign busy=!done;
 // Retained for Signal Tap; not exported as unconstrained wide pin buses.
 (* preserve *) reg [63:0] measured_total;
 reg [63:0] elapsed;
 eel_accelerator #(.P(P),.MAX_N(MAX_N),.MEMORY_LIMIT(192)) core(
  clk,dut_reset,1'b1,cfg_valid,cfg_write,cfg_addr,cfg_wdata,cfg_ready,cfg_rdata,
  req_valid,req_ready,req_write,req_addr,req_wdata,resp_valid,resp_error,resp_data,resp_ready,
  dut_busy,dut_done,dut_error);
 function [31:0] av(input integer i,k);av=(i+2*k)%7-3;endfunction
 function [31:0] bv(input integer k,j);bv=(3*k+j)%5-2;endfunction
 function [31:0] gold(input [7:0] index);
  begin case(index)
   0:gold=32'sd10;
   1:gold=-32'sd5;
   2:gold=32'sd0;
   3:gold=32'sd0;
   4:gold=-32'sd4;
   5:gold=32'sd8;
   6:gold=32'sd5;
   7:gold=32'sd2;
   8:gold=-32'sd4;
   9:gold=32'sd7;
   10:gold=32'sd3;
   11:gold=32'sd4;
   12:gold=32'sd3;
   13:gold=32'sd6;
   14:gold=-32'sd6;
   15:gold=-32'sd8;
   default:gold=0;
  endcase end
 endfunction
 always @*begin
  cfg_valid=0;cfg_write=0;cfg_addr=8'h08;cfg_wdata=0;
  if(state==CONFIG)begin
   cfg_valid=1;cfg_write=1;
   case(config_index)
    0:begin cfg_addr=8'h10;cfg_wdata=0;end
    1:begin cfg_addr=8'h18;cfg_wdata=64;end
    2:begin cfg_addr=8'h20;cfg_wdata=128;end
    3:begin cfg_addr=8'h28;cfg_wdata=4;end
    4:begin cfg_addr=0;cfg_wdata=1;end
    default:begin end
   endcase
  end
  if(state==CHECK_TOTAL)begin cfg_valid=1;cfg_addr=8'h40;end
  if(state==CHECK_COMPUTE)begin cfg_valid=1;cfg_addr=8'h30;end
  if(state==CHECK_READ)begin cfg_valid=1;cfg_addr=8'h48;end
  if(state==CHECK_WRITE)begin cfg_valid=1;cfg_addr=8'h50;end
  if(state==CHECK_MAC)begin cfg_valid=1;cfg_addr=8'h60;end
 end
 always @(posedge clk)begin
  if(reset)begin pending<=0;resp_valid<=0;resp_error<=0;resp_data<=0;pending_addr<=0;pending_data<=0;pending_write<=0;end
  else if(state==INIT)begin
   pending<=0;resp_valid<=0;resp_error<=0;
   if(init_index<16)memory[init_index]<=av(init_index/4,init_index%4);
   else if(init_index<32)memory[init_index]<=bv((init_index-16)/4,(init_index-16)%4);
   else memory[init_index]<=32'h1234567;
  end else begin
   if(resp_valid && resp_ready)resp_valid<=0;
   if(req_valid && req_ready)begin pending<=1;pending_addr<=req_addr;pending_write<=req_write;pending_data<=req_wdata;end
   if(pending)begin
    pending<=0;resp_valid<=1;resp_error<=pending_addr>=192 || pending_addr[1:0]!=0;
    if(pending_addr<192 && pending_addr[1:0]==0)begin
     if(pending_write)begin memory[pending_addr>>2]<=pending_data;resp_data<=0;end
     else resp_data<=memory[pending_addr>>2];
    end
   end
  end
 end
 always @(posedge clk)begin
  if(reset)begin state<=INIT;init_index<=0;check_index<=0;config_index<=0;pass<=0;fail<=0;elapsed<=0;measured_total<=0;end
  else begin
   if(state!=FINISH)elapsed<=elapsed+1;
   if(dut_error && state!=INIT)begin fail<=1;state<=FINISH;end
   else case(state)
    INIT:if(init_index==47)begin state<=CONFIG;config_index<=0;end else init_index<=init_index+1;
    CONFIG:if(config_index==4)state<=WAIT;else config_index<=config_index+1;
    WAIT:if(dut_done)state<=CHECK_TOTAL;
    CHECK_TOTAL:begin measured_total<=cfg_rdata;state<=CHECK_COMPUTE;end
    CHECK_COMPUTE:if(cfg_rdata!=10)begin fail<=1;state<=FINISH;end else state<=CHECK_READ;
    CHECK_READ:if(cfg_rdata!=128)begin fail<=1;state<=FINISH;end else state<=CHECK_WRITE;
    CHECK_WRITE:if(cfg_rdata!=64)begin fail<=1;state<=FINISH;end else state<=CHECK_MAC;
    CHECK_MAC:if(cfg_rdata!=64)begin fail<=1;state<=FINISH;end else begin state<=CHECK_C;check_index<=0;end
    CHECK_C:if(memory[32+check_index]!=gold(check_index))begin fail<=1;state<=FINISH;end
     else if(check_index==15)begin pass<=1;state<=FINISH;end else check_index<=check_index+1;
    default:begin end
   endcase
  end
 end
endmodule
