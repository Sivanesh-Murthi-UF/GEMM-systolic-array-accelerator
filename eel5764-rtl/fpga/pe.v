// Signed output-stationary PE. All data/accumulator state stalls together.
module eel_pe #(parameter DW=32, AW=32)(
 input wire clk,reset,clear,en,
 input wire signed [DW-1:0] a_in,b_in,
 output reg signed [DW-1:0] a_out,b_out,
 output reg signed [AW-1:0] acc,
 output wire overflow);
 localparam SW=((2*DW>AW)?2*DW:AW)+1;
 wire signed [2*DW-1:0] product=a_in*b_in;
 wire signed [SW-1:0] sum=
  {{(SW-2*DW){product[2*DW-1]}},product}+{{(SW-AW){acc[AW-1]}},acc};
 assign overflow=en && (sum[SW-1:AW-1]!={(SW-AW+1){sum[AW-1]}});
 always @(posedge clk) begin
  if(reset || clear)begin a_out<=0;b_out<=0;acc<=0;end
  else if(en)begin a_out<=a_in;b_out<=b_in;acc<=sum[AW-1:0];end
 end
endmodule
