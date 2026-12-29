// Elaboration fixture for test_relocated_layout.py. Each depth references
// its own model so a missing definition fails hierarchy checking.
module npu_sram_bank #(
    parameter DEPTH_WORDS = 1024,
    parameter WORD_BITS = 32
) (
    input clk, rw_en, r_en,
    input [WORD_BITS/8-1:0] rw_we,
    input [$clog2(DEPTH_WORDS)-1:0] rw_addr, r_addr,
    input [WORD_BITS-1:0] rw_wdata,
    output [WORD_BITS-1:0] rw_rdata, r_rdata
);
`ifdef NPU_SRAM_MACRO
    if (DEPTH_WORDS == 1024)
        alternate_sram_1024 u_macro (.addr(r_addr));
    else if (DEPTH_WORDS == 512)
        alternate_sram_512 u_macro (.addr(r_addr));
`endif
endmodule
