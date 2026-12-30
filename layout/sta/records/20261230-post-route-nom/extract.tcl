read_lef nom.tlef
read_lef cells.lef
read_lef macro.lef
read_def npu_top.def

set banks {}
foreach inst [[ord::get_db_block] getInsts] {
    if {[[$inst getMaster] getName] eq "sky130_sram_4kbyte_1rw1r_32x1024_8"} {
        lappend banks [$inst getName]
    }
}
puts "SRAM banks: [lsort $banks]"
if {[llength $banks] != 4} {error "expected four SRAM banks"}

define_process_corner -ext_model_index 0 nominal
extract_parasitics -ext_model_file nom.rules -lef_res
write_spef extracted.spef
