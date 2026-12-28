read_liberty <pdk-root>/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_lef <pdk-root>/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef
read_lef <pdk-root>/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef
read_lef <repo>/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef
read_verilog <repo>/rtl/synth/records/20261228-tds-20ns/repair/npu_top_synth.v
link_design npu_top
set report_path <repo>/rtl/synth/records/20261228-tds-20ns/repair/preplacement_original.rpt
report_check_types -max_capacitance -max_slew -violators -no_line_splits > $report_path
write_verilog <repo>/rtl/synth/records/20261228-tds-20ns/repair/npu_top_preplacement.original.v
