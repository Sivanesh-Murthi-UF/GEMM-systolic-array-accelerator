// Adapt only actual board pin assignments and LED polarity outside the core.
// Asynchronous reset assertion, two-flop synchronous release into clk domain.
module eel_board_top(input wire clk,reset_n,
 output wire led_pass,led_fail,led_done);
 reg [1:0] reset_sync;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)reset_sync<=2'b11;else reset_sync<={reset_sync[0],1'b0};
 end
 wire busy;
 eel_fpga_selftest #(.P(4),.MAX_N(256)) test(clk,reset_sync[1],led_pass,led_fail,led_done,busy);
endmodule
