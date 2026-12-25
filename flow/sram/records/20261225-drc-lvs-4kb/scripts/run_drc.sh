#!/usr/bin/env bash
# usage: run_drc.sh <repo-root> <sram_exclude true|false>   (cwd-independent; scratch outputs)
set -u
S=/tmp/i250-scratch; X="$2"; TOP=sky130_sram_4kbyte_1rw1r_32x1024_8
DECK="$HOME/.ciel/sky130A/libs.tech/klayout/drc/sky130A_mr.drc"
mkdir -p "$S/out/native-$X"
cd "$S/gds" && PDK=sky130A uvx --from "klayout-tools==0.10.8" klt drc --engine klayout --pdk sky130A \
  --deck-file "$DECK" --deck-var feol=true --deck-var beol=true --deck-var offgrid=true --deck-var seal=true \
  --deck-var floating_met=false --deck-var sram_exclude="$X" --deck-var top_cell=$TOP --deck-var thr=2 --top $TOP \
  --keep-deck-artifacts "$S/out/native-$X" --portable-paths --timeout-s 7000 \
  --expect-rule-categories 256 --negative-control planted.gds --negative-control-categories m1.2 \
  --format json -o "$S/out/native-$X/report.json" $TOP.gds > "$S/out/native-$X/stdout.json" 2> "$S/out/native-$X/stderr.txt"
echo $? > "$S/out/native-$X/exit.txt"
