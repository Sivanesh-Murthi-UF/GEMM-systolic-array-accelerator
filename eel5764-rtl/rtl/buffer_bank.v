// One bank per array row/column. Synchronous read, no bulk RAM reset.
// Used addresses are overwritten before a job computes. Writes and reads
// are scheduled in separate phases; read-during-write behavior is unused.
module eel_buffer_bank #(parameter DW=32,DEPTH=256,AB=8)(
 input wire clk,write_en,
 input wire [AB-1:0] write_addr,
 input wire [DW-1:0] write_data,
 input wire read_en,read_valid,
 input wire [AB-1:0] read_addr,
 output reg [DW-1:0] read_data);
 reg [DW-1:0] words[0:DEPTH-1];
 always @(posedge clk)begin
  if(write_en)words[write_addr]<=write_data;
  if(read_en)begin
   if(read_valid)read_data<=words[read_addr];else read_data<=0;
  end
 end
endmodule
