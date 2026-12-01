// CPU-controlled integer GEMM core. No CPU ISA, cache, AXI or DRAM model.
// Config: aligned 64-bit registers. Memory: one outstanding 32-bit word.
module eel_accelerator #(parameter P=4,MAX_N=256,
 parameter [63:0] MEMORY_LIMIT=64'h20000000)(
 input wire clk,reset,compute_enable,
 input wire cfg_valid,cfg_write,
 input wire [7:0] cfg_addr,
 input wire [63:0] cfg_wdata,
 output wire cfg_ready,
 output reg [63:0] cfg_rdata,
 output wire mem_req_valid,
 input wire mem_req_ready,
 output wire mem_req_write,
 output reg [63:0] mem_req_addr,
 output wire [31:0] mem_req_wdata,
 input wire mem_resp_valid,mem_resp_error,
 input wire [31:0] mem_resp_data,
 output wire mem_resp_ready,
 output wire busy,done,error);
 localparam IDLE=0,LOAD_A=1,LOAD_B=2,CLEAR=3,PRIME=4,RUN=5,STORE=6,ADVANCE=7;
 localparam AB=(MAX_N<=1)?1:$clog2(MAX_N);
 reg [3:0] state;
 reg [63:0] a_addr,b_addr,c_addr,dim_reg,error_code;
 reg [63:0] total_cycles,compute_cycles,memory_cycles,read_bytes,write_bytes,retries,macs;
 reg [8:0] n,h,w,ti,tj,load_row,load_col,load_k,store_row,store_col;
 reg [31:0] step;
 reg inflight,aborting,done_reg;
 wire soft_reset=cfg_valid && cfg_write && cfg_addr==0 && cfg_wdata==2;
 wire req_fire=mem_req_valid && mem_req_ready;
 wire resp_fire=mem_resp_valid && inflight;
 wire array_run=state==RUN && compute_enable && !aborting && !soft_reset;
 wire array_clear=state==CLEAR;
 wire boundary_read=(state==PRIME || (state==RUN && compute_enable)) && !aborting && !soft_reset;
 wire [31:0] boundary_step=(state==PRIME)?0:step+1;
 wire [P*32-1:0] left,top;
 wire [P*P*32-1:0] results;
 wire array_overflow;
 assign busy=state!=IDLE || aborting;
 assign done=done_reg;
 assign error=error_code!=0;
 assign cfg_ready=1'b1;
 assign mem_resp_ready=1'b1;
 assign mem_req_valid=(state==LOAD_A || state==LOAD_B || state==STORE) && !inflight && !aborting;
 assign mem_req_write=state==STORE;
 assign mem_req_wdata=(state==STORE)?results[(store_row*P+store_col)*32+:32]:32'b0;
 always @*begin
  mem_req_addr=0;
  if(state==LOAD_A)mem_req_addr=a_addr+4*((ti+load_row)*n+load_k);
  else if(state==LOAD_B)mem_req_addr=b_addr+4*(load_k*n+tj+load_col);
  else if(state==STORE)mem_req_addr=c_addr+4*((ti+store_row)*n+tj+store_col);
 end
 genvar q;
 generate for(q=0;q<P;q=q+1)begin:banks
  wire signed [32:0] k=$signed({1'b0,boundary_step})-q;
  wire valid_k=k>=0 && k<$signed({1'b0,n});
  eel_buffer_bank #(.DEPTH(MAX_N),.AB(AB)) ab(
   clk,state==LOAD_A && resp_fire && !mem_resp_error && !aborting && !soft_reset && load_row==q,
   load_k[AB-1:0],mem_resp_data,boundary_read,valid_k && q<h,k[AB-1:0],left[q*32+:32]);
  eel_buffer_bank #(.DEPTH(MAX_N),.AB(AB)) bb(
   clk,state==LOAD_B && resp_fire && !mem_resp_error && !aborting && !soft_reset && load_col==q,
   load_k[AB-1:0],mem_resp_data,boundary_read,valid_k && q<w,k[AB-1:0],top[q*32+:32]);
 end endgenerate
 eel_array #(.P(P)) array(clk,reset,array_clear,array_run,h,w,left,top,results,array_overflow);
 reg [31:0] useful;
 integer i,j,logical_k;
 always @*begin
  useful=0;logical_k=0;
  for(i=0;i<P;i=i+1)for(j=0;j<P;j=j+1)begin
   logical_k=$signed(step)-i-j;
   if(i<h && j<w && logical_k>=0 && logical_k<n)useful=useful+1;
  end
 end
 wire [63:0] matrix_bytes=4*dim_reg*dim_reg;
 wire dims_valid=dim_reg>=1 && dim_reg<=MAX_N && dim_reg<=256;
 wire addresses_valid=(a_addr[1:0]==0 && b_addr[1:0]==0 && c_addr[1:0]==0) &&
  matrix_bytes<=MEMORY_LIMIT &&
  a_addr<=MEMORY_LIMIT-matrix_bytes && b_addr<=MEMORY_LIMIT-matrix_bytes && c_addr<=MEMORY_LIMIT-matrix_bytes &&
  (a_addr+matrix_bytes<=b_addr || b_addr+matrix_bytes<=a_addr) &&
  (a_addr+matrix_bytes<=c_addr || c_addr+matrix_bytes<=a_addr) &&
  (b_addr+matrix_bytes<=c_addr || c_addr+matrix_bytes<=b_addr);
 always @*begin
  cfg_rdata=0;
  case(cfg_addr)
   8'h08:cfg_rdata=(busy?64'd2:64'd1)|(done_reg?64'd4:64'd0)|(error?64'd8:64'd0)|(aborting?64'd16:64'd0);
   8'h10:cfg_rdata=a_addr;8'h18:cfg_rdata=b_addr;8'h20:cfg_rdata=c_addr;
   8'h28:cfg_rdata=dim_reg;8'h30:cfg_rdata=compute_cycles;8'h38:cfg_rdata=memory_cycles;
   8'h40:cfg_rdata=total_cycles;8'h48:cfg_rdata=read_bytes;8'h50:cfg_rdata=write_bytes;
   8'h58:cfg_rdata=retries;8'h60:cfg_rdata=macs;8'h68:cfg_rdata=error_code;8'h70:cfg_rdata=P;
   default:cfg_rdata=0;
  endcase
 end
 always @(posedge clk)begin
  if(reset)begin
   state<=IDLE;inflight<=0;aborting<=0;done_reg<=0;error_code<=0;
   a_addr<=0;b_addr<=0;c_addr<=0;dim_reg<=0;n<=0;h<=0;w<=0;ti<=0;tj<=0;
   load_row<=0;load_col<=0;load_k<=0;store_row<=0;store_col<=0;step<=0;
   total_cycles<=0;compute_cycles<=0;memory_cycles<=0;read_bytes<=0;write_bytes<=0;retries<=0;macs<=0;
  end else begin
   if(busy)begin
    total_cycles<=total_cycles+1;
    if(array_run)compute_cycles<=compute_cycles+1;else memory_cycles<=memory_cycles+1;
   end
   if(req_fire)begin
    inflight<=1;
    if(mem_req_write)write_bytes<=write_bytes+4;else read_bytes<=read_bytes+4;
   end
   if(resp_fire)inflight<=0;
   if(soft_reset)begin
    done_reg<=0;error_code<=0;aborting<=1;
    if(!inflight && !req_fire)begin
     state<=IDLE;aborting<=0;a_addr<=0;b_addr<=0;c_addr<=0;dim_reg<=0;
     total_cycles<=0;compute_cycles<=0;memory_cycles<=0;read_bytes<=0;write_bytes<=0;retries<=0;macs<=0;
    end
   end else if(aborting)begin
    if(!inflight)begin
     state<=IDLE;aborting<=0;a_addr<=0;b_addr<=0;c_addr<=0;dim_reg<=0;
     total_cycles<=0;compute_cycles<=0;memory_cycles<=0;read_bytes<=0;write_bytes<=0;retries<=0;macs<=0;
    end
   end else begin
    if(cfg_valid && cfg_write)begin
     if(busy)error_code<=2;
     else case(cfg_addr)
      8'h00:begin
       if(cfg_wdata!=1)error_code<=1;
       else begin
        done_reg<=0;error_code<=0;
        if(!dims_valid)error_code<=3;
        else if(!addresses_valid)error_code<=4;
        else begin
         n<=dim_reg[8:0];h<=(dim_reg<P)?dim_reg[8:0]:P;w<=(dim_reg<P)?dim_reg[8:0]:P;
         ti<=0;tj<=0;load_row<=0;load_col<=0;load_k<=0;store_row<=0;store_col<=0;step<=0;
         total_cycles<=0;compute_cycles<=0;memory_cycles<=0;read_bytes<=0;write_bytes<=0;retries<=0;macs<=0;
         state<=LOAD_A;
        end
       end
      end
      8'h10:a_addr<=cfg_wdata;8'h18:b_addr<=cfg_wdata;8'h20:c_addr<=cfg_wdata;8'h28:dim_reg<=cfg_wdata;
      default:error_code<=1;
     endcase
    end
    if(resp_fire && mem_resp_error)begin error_code<=5;state<=IDLE;done_reg<=0;end
    else case(state)
     LOAD_A:if(resp_fire)begin
      if(load_k+1<n)load_k<=load_k+1;
      else begin
       load_k<=0;
       if(load_row+1<h)load_row<=load_row+1;
       else begin load_row<=0;load_col<=0;state<=LOAD_B;end
      end
     end
     LOAD_B:if(resp_fire)begin
      if(load_col+1<w)load_col<=load_col+1;
      else begin
       load_col<=0;
       if(load_k+1<n)load_k<=load_k+1;
       else begin load_k<=0;state<=CLEAR;end
      end
     end
     CLEAR:begin step<=0;state<=PRIME;end
     PRIME:state<=RUN;
     RUN:if(compute_enable)begin
      macs<=macs+useful;
      if(array_overflow)begin error_code<=6;state<=IDLE;done_reg<=0;end
      else if(step==n+h+w-3)begin store_row<=0;store_col<=0;state<=STORE;end
      else step<=step+1;
     end
     STORE:if(resp_fire)begin
      if(store_col+1<w)store_col<=store_col+1;
      else begin
       store_col<=0;
       if(store_row+1<h)store_row<=store_row+1;else state<=ADVANCE;
      end
     end
     ADVANCE:begin
      load_row<=0;load_col<=0;load_k<=0;
      if(tj+P<n)begin tj<=tj+P;w<=(n-tj-P<P)?n-tj-P:P;state<=LOAD_A;end
      else if(ti+P<n)begin
       ti<=ti+P;tj<=0;h<=(n-ti-P<P)?n-ti-P:P;w<=(n<P)?n:P;state<=LOAD_A;
      end else begin state<=IDLE;done_reg<=1;end
     end
     default:begin end
    endcase
   end
  end
 end
endmodule
