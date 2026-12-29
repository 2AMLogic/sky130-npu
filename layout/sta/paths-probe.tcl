# Auxiliary OpenROAD probe for the pre-route STA read (layout/sta), one corner.
#
# `klt sta` reports one worst path per check type, has no through/from/to
# selector for internal pins, and its path stages carry no fanout or load. This
# probe re-runs the generated klt sta Tcl's preamble (same Liberty, LEF,
# netlist, clock; no wire-load model) and asks OpenSTA directly for:
#
#   1. setup and hold, split into macro paths (ending at a macro input, or
#      launched by a macro output) and other paths (flop to flop)
#   2. the worst controller->array, controller->requantizer and
#      requantizer->requantizer setup paths, with fanout, load and slew per net
#      (BLOCK: each set's worst slack and violating endpoints)
#   3. the controller->requantizer paths again, per controller register group
#   4. each requantizer destination register's worst setup path from every
#      flop (DEST) and from single-cycle launches only (LIVEDEST)
#
# Its output is probe output, never `klt sta` output.
#
# TEMPLATE, committed free of host paths: run.sh substitutes @STA_*@ per corner
# into the scratch directory and runs the result there.

read_liberty @STA_STD_LIB@
read_liberty inputs/macro_tt.lib
read_lef @STA_STD_TLEF@
read_lef @STA_STD_LEF@
read_lef inputs/macro.lef
read_verilog inputs/npu_top_synth.v
link_design npu_top
set_cmd_units -time ns -capacitance pF
create_clock -name clk -period @STA_CLK_PERIOD@ [get_ports @STA_CLK_PORT@]

set macro_ref sky130_sram_4kbyte_1rw1r_32x1024_8
set macros [get_cells -hierarchical -filter "ref_name == $macro_ref"]
puts "PROBE corner: @STA_CORNER@"
puts "PROBE macro instances found: [llength $macros]"

# Flip-flops by hierarchy block, and the controller's by the register they hold
# (the Q net name without its bit index).
set flops {}
array set block {u_ctrl {} u_array {} u_rq {}}
array set group {}
array set rq_dest {}
# The register a flop holds: its Q net name without bit / lane indices.
proc held {cell} {
    set q [get_pins -of_objects $cell -filter {direction == output}]
    set net [get_full_name [get_nets -of_objects $q]]
    return [regsub -all {\[[0-9]+\]} [lindex [split $net /] end] ""]
}
foreach cell [all_registers -cells] {
    if {[get_property $cell ref_name] eq $macro_ref} continue
    lappend flops $cell
    set name [get_full_name $cell]
    set top [lindex [split $name /] 0]
    if {[info exists block($top)]} { lappend block($top) $cell }
    if {$top eq "u_ctrl"} {
        lappend group([held $cell]) $cell
    }
    if {$top eq "u_rq"} { lappend rq_dest([held $cell]) $cell }
}
puts "PROBE flip-flops: [llength $flops]; u_ctrl [llength $block(u_ctrl)], u_array [llength $block(u_array)], u_rq [llength $block(u_rq)]"

# Path objects do not outlive the next find_timing_paths call, so each slack is
# read into a string before querying again.
proc worst_slack {from to delay} {
    set worst [find_timing_paths -from $from -to $to -path_delay $delay -sort_by_slack]
    if {![llength $worst]} { return none }
    return [format %.5f [sta::time_sta_ui [[lindex $worst 0] slack]]]
}
proc violators {from to delay} {
    return [llength [find_timing_paths -from $from -to $to -path_delay $delay \
        -group_path_count 1000000 -endpoint_path_count 1 -slack_max 0.0]]
}

# split: <set> <max|min> <worst slack> <violating endpoints>, plus the worst
# path of each set in full.
proc split_report {label from to} {
    foreach delay {max min} {
        set slack [worst_slack $from $to $delay]
        puts "SPLIT\t$label\t$delay\t$slack\t[violators $from $to $delay]"
        puts "===SPLIT_${label}_${delay}==="
        report_checks -from $from -to $to -path_delay $delay -group_path_count 1 -digits 3
    }
}
split_report macro_in $flops $macros
split_report macro_out $macros $flops
split_report other $flops $flops

proc breakdown {label from to} {
    puts "===PATH_${label}_BEGIN==="
    report_checks -from $from -to $to -path_delay max -group_path_count 1 \
        -fields {fanout capacitance slew} -digits 3
    puts "===PATH_${label}_END==="
}
breakdown ctrl_array $block(u_ctrl) $block(u_array)
breakdown ctrl_rq $block(u_ctrl) $block(u_rq)
breakdown rq_rq $block(u_rq) $block(u_rq)
# The same three sets as one line each (launch flops, worst setup slack, violating
# endpoints), so the controller->array set -- acc_clr -- is tabulated with a count.
foreach {label from to} [list ctrl_array $block(u_ctrl) $block(u_array) ctrl_rq $block(u_ctrl) $block(u_rq) rq_rq $block(u_rq) $block(u_rq)] {
    puts "BLOCK\t$label\t[llength $from]\t[worst_slack $from $to max]\t[violators $from $to max]"
}

foreach reg [lsort [array names group]] {
    set slack [worst_slack $group($reg) $block(u_rq) max]
    if {$slack eq "none"} continue
    puts "GROUP\t$reg\t[llength $group($reg)]\t$slack\t[violators $group($reg) $block(u_rq) max]"
    breakdown ctrl_rq_from_${reg} $group($reg) $block(u_rq)
}
# The same endpoints from the other two launch blocks, for comparison.
foreach src {u_array u_rq} {
    set slack [worst_slack $block($src) $block(u_rq) max]
    puts "GROUP\t($src)\t[llength $block($src)]\t$slack\t[violators $block($src) $block(u_rq) max]"
}
# Which requantizer pipeline register misses, over every flop-to-flop path.
foreach reg [lsort [array names rq_dest]] {
    set slack [worst_slack $flops $rq_dest($reg) max]
    puts "DEST\t$reg\t[llength $rq_dest($reg)]\t$slack\t[violators $flops $rq_dest($reg) max]"
    breakdown into_rq_${reg} $flops $rq_dest($reg)
}
# The same over single-cycle launches only. The controller's per-tile
# configuration registers (act_shift, act_mult, act_relu: written only in
# S_IDLE on an accepted START, npu_ctrl.v) hold for the whole tile, so a path
# they launch is real but is captured many cycles later; every other flop
# can change on any cycle. LIVE rows are the single-cycle reading.
set live {}
foreach cell $flops {
    set name [get_full_name $cell]
    set top [lindex [split $name /] 0]
    if {$top eq "u_ctrl" && [lsearch -exact {act_shift act_mult act_relu} [held $cell]] >= 0} continue
    lappend live $cell
}
puts "PROBE single-cycle launch flops (LIVE rows): [llength $live] of [llength $flops]; excluded: the controller's act_shift, act_mult, act_relu"
puts "LIVE\t(u_rq)\t[llength $live]\t[worst_slack $live $block(u_rq) max]\t[violators $live $block(u_rq) max]"
foreach reg [lsort [array names rq_dest]] {
    set slack [worst_slack $live $rq_dest($reg) max]
    if {$slack eq "none"} continue
    puts "LIVEDEST\t$reg\t[llength $rq_dest($reg)]\t$slack\t[violators $live $rq_dest($reg) max]"
}
puts "PROBE done"
