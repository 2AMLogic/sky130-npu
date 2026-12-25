#!/usr/bin/env bash
set -u
S=/tmp/i250-scratch; TOP=sky130_sram_4kbyte_1rw1r_32x1024_8
DECK="$HOME/.ciel/sky130A/libs.tech/klayout/drc/sky130A_mr.drc"
mkdir -p "$S/out/planted"
cd "$S/gds" && PDK=sky130A uvx --from "klayout-tools==0.10.8" klt drc --engine klayout --pdk sky130A \
  --deck-file "$DECK" --deck-var feol=true --deck-var beol=true --deck-var offgrid=true --deck-var seal=true \
  --deck-var floating_met=false --deck-var sram_exclude=false --deck-var top_cell=$TOP --deck-var thr=2 --top $TOP \
  --keep-deck-artifacts "$S/out/planted" --portable-paths --timeout-s 5000 --expect-rule-categories 256 \
  --format json -o "$S/out/planted/report.json" planted.gds > "$S/out/planted/stdout.json" 2> "$S/out/planted/stderr.txt"
echo $? > "$S/out/planted/exit.txt"
