`timescale 1ns/1ps

// This fixture returns data 7 ns after the falling edge to exercise the
// 50 MHz target's 10 ns window before the consuming edge.
module sram_bank_read_delay #(
    parameter DEPTH_WORDS = 1024
) (
    input wire clk,
    input wire rw_en,
    input wire [3:0] rw_we,
    input wire [$clog2(DEPTH_WORDS)-1:0] rw_addr,
    input wire [31:0] rw_wdata,
    output reg [31:0] rw_rdata,
    input wire r_en,
    input wire [$clog2(DEPTH_WORDS)-1:0] r_addr,
    output reg [31:0] r_rdata
);
    reg [31:0] mem [0:DEPTH_WORDS-1];
    reg rw_read, r_read;
    reg [31:0] rw_pending, r_pending;

    always @(posedge clk) begin
        rw_read <= rw_en && (rw_we == 0);
        r_read <= r_en;
        if (rw_en && rw_we == 0) rw_pending <= mem[rw_addr];
        if (r_en) r_pending <= mem[r_addr];
        for (integer lane = 0; lane < 4; lane = lane + 1)
            if (rw_en && rw_we[lane])
                mem[rw_addr][lane*8 +: 8] <= rw_wdata[lane*8 +: 8];
    end

    always @(negedge clk) begin
        if (rw_read) rw_rdata <= #7 rw_pending;
        if (r_read) r_rdata <= #7 r_pending;
    end
endmodule
