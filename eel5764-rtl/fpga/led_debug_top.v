module led_debug_top (
    input  wire clk,
    input  wire reset_n,
    output wire led_pass,
    output wire led_fail,
    output wire led_done
);

    // FPGA power-up initialization.
    // External reset deliberately does not affect this counter.
    reg [24:0] count = 25'd0;

    always @(posedge clk)
        count <= count + 1'b1;

    assign led_pass = 1'b1;       // D2: always ON
    assign led_done = count[24];  // D3: clock heartbeat
    assign led_fail = ~reset_n;   // D9: reset input is LOW

endmodule