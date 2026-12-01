`timescale 1ns/1ps
module tb_selftest;
 reg clk=0;always #5 clk=~clk;
 reg reset=1;wire pass,fail,done,busy;
 eel_fpga_selftest dut(clk,reset,pass,fail,done,busy);
 wire board_pass,board_fail,board_done;
 eel_board_top board(clk,!reset,board_pass,board_fail,board_done);
 integer round,watchdog;
 initial begin
  for(round=0;round<2;round=round+1)begin
   reset=1;repeat(3)@(negedge clk);reset=0;watchdog=0;
   while(!done)begin @(negedge clk);watchdog=watchdog+1;if(watchdog>10000)$fatal(1,"selftest timeout");end
   if(!pass || fail)$fatal(1,"FPGA wrapper failed");
   $display("FPGA_WRAPPER_PASS round=%0d clocks=%0d",round,watchdog);
   repeat(10)@(negedge clk);if(!board_done || !board_pass || board_fail)$fatal(1,"board reset wrapper failed");
   if(!pass || !done || fail)$fatal(1,"sticky result lost");
  end
  $finish;
 end
endmodule
