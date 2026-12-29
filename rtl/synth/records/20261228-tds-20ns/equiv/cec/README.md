# cec.py logs (Yosys 0.67+post b8e7da6f, its yosys-abc)

Run from the record directory; `WORKDIR` is any scratch directory. `C` is
`../20261115-sky130-hd/npu_top_synth.v`; `aliasfix.v` / `aswritten.v` are
`gzip -dc` of `repair/npu_top_preplacement.aliasfix.v.gz` / `.v.gz`.

    python3 cec.py $C target/npu_top_synth.v WORKDIR --modules
    python3 cec.py $C adders/npu_top_synth.v WORKDIR --modules
    python3 cec.py $C adders/npu_top_synth.v WORKDIR --modules --mutate   # must exit 1
    python3 cec.py target/npu_top_synth.v aliasfix.v WORKDIR              # flat
    python3 cec.py target/npu_top_synth.v aswritten.v WORKDIR             # must be refused

`cec.log` holds the first four, `aswritten-control.log` the last.
