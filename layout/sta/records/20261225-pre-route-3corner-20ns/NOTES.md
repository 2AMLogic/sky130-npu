# 20261225-pre-route-3corner-20ns -- pre-route STA at tt / ss / ff, 20 ns, and why two path families miss

**Pre-route, netlist estimate, ideal clock, no wire-load model (net load is pin
capacitance only). No Fmax claim; not measured; not item 5 evidence.** The
SRAM macro is held at its TT view at every corner, so at ss and ff only paths
that touch no macro pin are graded.

**Headline.** At `ss_100C_1v60`, the corner the 50 MHz target is graded at,
the cycle misses by up to 22.07 ns (2150 endpoints), for two different
reasons:

| Path family | Endpoints violating at ss | Worst ss slack | Worst tt slack | Dominant cause |
|---|---|---|---|---|
| controller -> PE array (`acc_clr`) | 2048 | -19.285 | -0.984 | **load**: one gate drives 320 pins |
| into the requantizer (all three pipeline registers) | 102 | -22.073 | +0.444 | **logic depth**: ripple-carry chains |

The second one is structural: buffering does not touch it.

## Control

`control.txt`: the netlist sha256 (`0eef5aff...`, record
`20261115-sky130-hd`) equals the one `20261114-pre-route-tt-20ns` timed, and
tt reproduces **-0.98389 ns** (1984 setup violations) although klt moved from
0.9.1 to 0.10.8.

## Slack split (ns; violating endpoints in brackets)

| Corner | Paths | Setup | Hold |
|---|---|---|---|
| tt | macro (in / out) | +16.211 / +8.768 (0) | +0.470 / +10.511 (0) |
| tt | other | -0.984 (1984) | +0.310 (0) |
| ss | macro, **not graded** | +12.210 / +7.817 (0) | +0.875 / +10.696 (0) |
| ss | other | **-22.073 (2150)** | +0.642 (0) |
| ff | macro, **not graded** | +17.811 / +9.199 (0) | +0.322 / +10.443 (0) |
| ff | other | +7.202 (0) | +0.187 (0) |

The macro rows at ss and ff mix a slow or fast standard-cell deck with TT macro
delays and TT constraints. They are printed for completeness and mean nothing
as corner results. There is no Fmax here either: the `fmax_mhz` fields in
`sta.json` are OpenSTA's estimate and are not claimed.

## What each corner loaded

`generated-sta-<corner>.tcl` (what klt ran) and `tool-versions.txt`: each
corner reads its own `sky130_fd_sc_hd__<corner>.lib` plus the **TT** macro
view `..._TT_1p8V_25C.lib` (sha256 `6331177b...`, OpenRAM analytical model,
pinned in `reuse.lock.json`). The SS and FF macro views
(`usable_for_signoff: false`) were read for no number; the runner stops if the
request maps a corner to any other macro Liberty.

## Path breakdowns

`summary.md` has a stage table for every probed path at every corner: driver
pin, cell, fanout, load, output slew, delay, and the sum against the reported
arrival. It is generated from `probe-<corner>.txt` (**probe output, not
`klt sta` output**) by `layout/sta/breakdown.py`, which also fails if the
probe's worst slack differs from `klt sta`'s at any corner.

**High-fanout threshold: 16.** A stage is *high-fanout* if its own net drives
more than 16 pins, *after-HF* if its input net does (its delay is inflated by
the slow input edge), else *logic*. These are the delays a buffering step could
and could not plausibly recover. `summary.md` repeats the split at 8 and 32.

| Path | Corner | Arrival (ns) | Stages | high-fanout | after-HF | logic |
|---|---|---|---|---|---|---|
| controller -> array | tt | 20.837 | 8 | 18.725 | 1.005 | 1.106 |
| controller -> array | ss | 39.001 | 9 | 31.574 | 4.664 | 2.762 |
| controller -> requantizer | tt | 19.428 | 59 | 0 | 0 | 19.424 |
| controller -> requantizer | ss | 41.767 | 59 | 0 | 0 | 41.766 |

(Stage delays are printed to 3 digits, so sums can differ from the arrival by
a few ps.)

### Controller -> array: load

`acc_clr` = `(state == FEED) && (cnt == 0)`. Its driver is a single `nor4_1`
(`u_ctrl/_1584_`) with **fanout 320, 0.66 pF at ss**. That one stage and the
one after it are 36.2 of 39.0 ns at ss (19.7 of 20.8 at tt). The netlist has
buffers inside each PE but nothing between the controller and the 64 PEs. The
launch is genuinely single-cycle: the accumulators clear in the first FEED
cycle.

**The delay value itself is an extrapolation.** The output slew of that gate is
41.6 ns at ss; the library's characterisation tables stop at 5 ns and its
`max_transition` is 1.5 ns (`sta.json` `electrical_checks` flags it). Read the
number as "badly overloaded", not as a delay. The ff table even shows a
negative after-HF delay, from the same cause.

**What a pipeline stage would have to save: the wrong tool.** A register on
`acc_clr` leaves a register driving the same 320 pins. What this needs is a
buffer tree (placement-based repair or a synthesis fanout limit) or
replicated clear registers. The other stages on the path sum to 2.8 ns at ss.
Whether a buffered net then closes is not shown here; #46 and the routed design
answer that.

### Controller -> requantizer: depth

Worst path: `act_shift[0]` (`u_ctrl/_1945_`) -> `lane_out` in `npu_requant`
-> `out_word` (`u_rq/_28407_`). `lane_out` builds the rounding constant from
`shift - 1`, adds it to the 50-bit product, shifts, and saturates, in one
cycle. 37 of the 59 stages are `maj3` carry cells (30.3 of 41.8 ns at ss). No
net on the path drives more than 8 pins.

#### Is it a true single-cycle path? (from the RTL)

**The `act_shift` launch is not.** `act_shift` is written only in `npu_ctrl`
`S_IDLE` on an accepted START (and cleared by `rst`). The FSM then spends
K >= 1 cycles in FEED and `2*ARRAY_N` = 16 in WAIT before the first DRAIN
cycle, and the requantizer registers `t_q` and `p_q` before `out_word`; the
first `out_word` that uses the new shift is captured at least 20 edges after
`act_shift` changed. `out_word` loads every cycle, but is consumed only under
`rq_vld`. `S_TAIL` holds the FSM until the pipeline has emptied, so
`act_shift` cannot change under a tile in flight. The same argument covers
`act_mult` and `act_relu`. No timing exception is added here.

**That does not remove the violation.** The same adder, shifter and saturation
are launched by `p_q`, which changes every drain cycle and is captured into
`out_word` one edge later:

| Launch -> capture (ss) | Single-cycle? | Arrival | Slack | Stages |
|---|---|---|---|---|
| `p_q` -> `out_word` | **yes** | 39.429 | **-19.735** | 57, all logic (37 `maj3`, 30.2 ns) |
| `drain_idx` (`cnt`) -> accumulator mux -> `acc + bias` -> `t_q` | **yes** | 24.696 | **-4.986** | 43, all logic |
| `act_mult` -> multiplier -> `p_q` | no (static) | 23.058 | -3.348 | 59, all logic |
| `act_shift` -> `out_word` | no (static) | 41.767 | -22.073 | 59, all logic |

`summary.md` counts 58 violating endpoints launched from the requantizer's own
registers: at most 32 are `out_word`, so at least 26 are `p_q` endpoints
launched by `t_q`, also single-cycle (their slack is no worse than -3.348). All three requantizer stages
miss at ss (`t_q`, `p_q`, `out_word`). At tt they all pass, `out_word` by only
0.444 ns before any wire delay.

#### What a pipeline stage there would have to save

On `p_q` -> `out_word` at ss: 19.74 ns of slack. Cutting it once gives two
halves, each with 20 - 0.306 (setup) - 0.557 (clock-to-Q) = 19.14 ns for
logic, 38.27 ns in all. The existing chain has 38.87 ns of logic after its
launch flop. **So one added register in this gate chain is 0.6 ns short even
if the cut were perfectly balanced**, before any wire delay or skew. It takes
two added stages, or one stage plus a shallower adder. `t_q` (-5.0 ns) and
`p_q` (-3.3 ns) need their own remedy, since a cut in `lane_out` does nothing
for them.

This is arithmetic on the existing netlist, not a synthesis result. That
netlist was synthesized with no timing constraint
(`rtl/synth/synth-request.json` `clock_period_ns: null`), and the adders came
out ripple-carry. A timing-driven synthesis or a parallel-prefix adder could
change the depth a lot; neither was tried. Any RTL or synthesis change is
outside this record and should be weighed against #43.

## What this leaves open

- The macro at ss and ff (gaps G1 / G2): nothing here grades it.
- Wire delay, clock skew and buffering: post-route, #46. Wire load can only
  lengthen the requantizer paths; what happens to the array net depends on the
  buffering applied.
- Tool gap, described generically per the friction protocol: `klt sta` path
  stages carry no fanout or load, and there is still no from/to selector
  (klayout-tools#5754), hence `paths-probe.tcl`.
