read_liberty /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
read_lef /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef
read_lef /home/ubuntu/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef
read_lef /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.lef
read_verilog /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/npu_top_preplacement.pending.v
link_design npu_top
set report_path /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/preplacement_candidate.rpt
report_check_types -max_capacitance -max_slew -violators -no_line_splits > $report_path
set sinks_path /home/ubuntu/.cache/loom/session-scratch/0110acf3-8129-408b-b701-270bae1c8f19/cargo-target/base278/rtl/synth/records/20261229-tds-20ns-combined/combined/preplacement_sinks.txt

set_cmd_units -time ns -capacitance pF
utl::metric_float preplacement__area_um2 [expr {[rsz::design_area] * 1e12}]
foreach {key mode} {setup max hold min} {
    set slack [sta::worst_slack_cmd $mode]
    if {abs($slack) < 1e29} {
        utl::metric_float preplacement__${key}_slack_ns [expr {$slack * 1e9}]
    }
}
set worst ""
set sinks [open $sinks_path r]
while {[gets $sinks name] >= 0} {
    set pin [sta::find_pin $name]
    set cut [string last / $name]
    if {$pin eq "NULL" && $cut > 0} {
        # In a flat netlist the brackets of a generate block's instance name
        # are literal characters, and only an escaped lookup finds them.
        set instance [string map {[ \\[ ] \\]} [string range $name 0 $cut-1]]
        set pin [sta::find_pin $instance[string range $name $cut end]]
    }
    if {$pin eq "NULL"} { error "cannot resolve sink pin: $name" }
    foreach property {arrival_max_rise arrival_max_fall} {
        set arrival [get_property $pin $property]
        if {![string is double -strict $arrival] || abs($arrival) >= 1e29} continue
        if {$worst eq "" || $arrival > $worst} { set worst $arrival }
    }
}
close $sinks
if {$worst ne ""} { utl::metric_float preplacement__worst_arrival_ns $worst }

