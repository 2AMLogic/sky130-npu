read_liberty /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_lef /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef
read_lef /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef
read_lef /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef
read_verilog /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/npu_top_synth.v
link_design npu_top
set report_path /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/preplacement_original.rpt
report_check_types -max_capacitance -max_slew -violators -no_line_splits > $report_path
write_verilog /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/npu_top_preplacement.original.v
