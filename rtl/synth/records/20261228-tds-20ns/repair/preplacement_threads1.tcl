read_liberty <pdk-root>/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_lef <pdk-root>/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef
read_lef <pdk-root>/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef
read_lef <repo>/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef
read_verilog <repo>/rtl/synth/records/20261228-tds-20ns/repair/npu_top_synth.v
link_design npu_top
set report_path <repo>/rtl/synth/records/20261228-tds-20ns/repair/preplacement_threads1.rpt
report_check_types -max_capacitance -max_slew -violators -no_line_splits > $report_path
set candidate <repo>/rtl/synth/records/20261228-tds-20ns/repair/npu_top_preplacement.threads1.v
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

