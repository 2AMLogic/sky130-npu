read_liberty /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_lef /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef
read_lef /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef
read_lef /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef
read_verilog /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/npu_top_synth.v
link_design npu_top
set report_path /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/preplacement_threads1.rpt
report_check_types -max_capacitance -max_slew -violators -no_line_splits > $report_path
set candidate /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/npu_top_preplacement.threads1.v
set_dont_use {sky130_fd_sc_hd__lpflow_*}
set_dont_use {sky130_fd_sc_hd__probe*}
set_max_fanout 16 [current_design]

set keep [dict create]
set checks [open $report_path r]
while {[gets $checks row] >= 0} {
    if {[string first "(VIOLATED)" $row] < 0} continue
    if {![regexp {^\s*(\S.*?)\s+\S+\s+\S+\s+\S+\s+\(VIOLATED\)\s*$} $row -> name]} {
        error "cannot read electrical violation: $row"
    }
    set pin [sta::find_pin $name]
    if {$pin eq "NULL"} { error "cannot resolve violating pin: $name" }
    if {[$pin is_top_level_port]} {
        set net [[$pin term] net]
    } else {
        set net [$pin net]
    }
    if {$net eq "NULL"} { error "no net for violating pin: $name" }
    dict set keep [get_full_name $net] 1
}
close $checks
if {[dict size $keep]} {
    foreach net [get_nets *] {
        if {![dict exists $keep [get_full_name $net]]} { set_dont_touch $net }
    }
    repair_design -pre_placement
    write_verilog $candidate
}

