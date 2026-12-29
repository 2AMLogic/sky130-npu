# Macro supply pins connected with sky130hd routing settings on Spot

**Status: collected 2026-12-29. Not routed: the job hit its eight-hour cap
and no GDS, DEF or netlist came back. The first detailed-route pass ended at
0 violations; the re-route that follows antenna repair did not converge.** See
[Result](#result).

This is the first run under the operator ruling of 2026-12-28 on #43: keep
running layout attempts on Spot until the wiring completes, starting from the
track-aligned origins, with the macro supply pins connected through the two
klayout-tools fixes that closed (klayout-tools#10923, #11122), changing what
the last run showed to be wrong and never repeating an unchanged run.

## What the last run showed to be wrong

`20261224-track-aligned-origins` (PR #248) closed global routing at zero
overflow with every macro terminal on the routing grid, and then:

- Each macro's `vccd1` and `vssd1` were on no net (`PDN-0189`, 8 warnings, as
  in every record before it).
- Detailed routing was stopped 13 minutes into its third iteration, after
  108,986 violations in the first and 80,336 in the second, each iteration 35
  to 39 minutes on two threads of a loaded shared host. Of the first
  iteration's violations, 70 % were `Short` on met1 (76,703); met2 carried
  6,598 and met3 2,213.

This run changes those three things and nothing else in the floorplan.

## What changed in the request

[Request](par-request.json) · [Previous request](../20261224-track-aligned-origins/par-request.json)

| Field | Previous run | This run | Why |
|---|---|---|---|
| `power.global_connections` | absent | `^vccd1$` to power, `^vssd1$` to ground | klt 0.10.14 (klayout-tools#10923). The `sky130hd` preset's rules name the standard cells' pins; these two tie the macro rings to `VDD`/`VSS`. |
| `power.require_connected_supplies` | absent | `true` | Fails the floorplan stage if any supply pin is left off a net, on the wrong one, or unmeasured. |
| `macros[].halo` | absent | 2.0 µm | Gives `pdngen` a macro grid per bank, whose met4-to-met5 stacks reach the rings (klayout-tools#11122's contact check says how). 2.0 µm is the sky130hd reference PDN's macro halo. |
| `macros[].require_pins_on_track` | absent | `true` | Fails the floorplan stage if any macro pin has no routing track across it, so the `r49-w05` origins cannot drift off the grid unnoticed (klt 0.10.14, klayout-tools#10922). |
| `route_layer_adjustments` | absent (0 %) | `met1-met5`: 0.2 | The sky130hd platform's global-routing capacity reduction, in its `fastroute.tcl` and in klt's own "Global routing layers" note; no earlier record applied it. Aimed at the met1 shorts. |
| `route_clock_layers` | absent (met1-met5) | `met3-met5` | The same platform setting (`MIN_CLK_ROUTING_LAYER`): clock nets off met1 and met2. |
| `threads` | 2 | 32 | The `heavylong` instance's vCPU count. **A rerun must match it.** |

Unchanged: the four origins, orientations, the 2800 × 1491.6 µm die and core,
the 20 ns clock, seed 1, `target_stage: route`, the netlist, both macro views.
The staged netlist and macro views hash the same as in the previous record
(`inputs.sha256`, once collected: netlist `0eef5aff…`, LEF `ff569537…`, GDS
`44e7cccb…`).

Each change is a lever, and they are bundled; a result cannot attribute
itself to one of them. They were bundled because a run costs hours and the
two routing settings and the halo are each the platform's own reference value
rather than a tuning guess. If this run fails, the next one takes them apart.

## The check before the run

[host-probe/](host-probe/README.md) holds four short runs on the dispatch
host with klt 0.10.14 before the Spot job was spent: the connection rules
alone remove `PDN-0189`; `pg_pin_stubs` cannot reach the inner `vssd1` ring
from outside (4 of 8 stubs fail); a macro with `halo` gets a macro grid and,
on the DEF written at `place`, every macro supply pin is touched by wiring of
its net (`power.macro_pg_pins.untouched: []`, `warnings: []`); the committed
request at `floorplan` reports 0 unconnected, 0 crossed, and 0 of 500 macro
pins off the routing grid.

## Where it runs

Not on a dispatch worker. [batch-submit.json](batch-submit.json) is the
submission: `layout/batch.sh submit` archived commit `f4c2861f` of this
branch and ran `layout/run-batch.sh --record 20261228-spot-macro-supply` as
one `repo-script` job (2am `infra/aws/repo-script-submit.py`) on the
`heavylong` profile: the `eda-batch-runner-heavy` image on a 32-vCPU Spot
instance, 28,800 s cap, so the route is cut off by neither a builder step's
time limit nor the `heavy` profile's two hours.

The first launch was refused for the shared Spot vCPU budget after the
600-second wait ([batch-submit.log](batch-submit.log)); the shard stayed
staged and `layout/batch.sh launch` launched it six minutes later on the
same job id, after the checks that say it never started.

Tools on the instance, each checked by `layout/run.sh` before anything was
staged:

- klt 0.10.14, the `flow/toolchain.json` pin, installed into the job's venv
  with `--pip klayout-tools==0.10.14` (the image bakes klt 0.10.0).
- OpenROAD `26Q4-1310-g98c6045c72`, the image's own build, pinned at
  `flow/toolchain.json` `.batch.openroad`. **Not the build of every earlier
  record** (`26Q3-1510-g6cb3f2b704`, the host lane's docker image).
- sky130A at open_pdks `f6eeac7d`, the image's own PDK under `/opt/pdk`.
- Image `ami-0acb2e711dd62cf72` (built 2026-12-11, pin digest `47c3d107…`),
  which the launcher reported as stale against 2am's current heavy pins; the
  stale pin is klt 0.10.9, which this run does not use.

Collect with `./layout/batch.sh collect --record 20261228-spot-macro-supply`.
The job declares the record directory and the OpenROAD stage logs as its
outputs, so a run the cap cuts off still returns every line OpenROAD printed;
the harness uploads outputs when the job ends, not during it.

## Result

Collected with `./layout/batch.sh collect` on 2026-12-29:
[batch-status.json](batch-status.json), [batch-run.json](batch-run.json),
[batch-group.json](batch-group.json), [batch-harness.log](batch-harness.log)
and ten OpenROAD stage logs (`openroad-<id>-stdout.log.gz`, two of each
stage). [route-iterations.txt](route-iterations.txt) tabulates the two route
logs. `route-iterations.py` records each numbered iteration within its
`detailed_route` call. From the repository root,
`python3 layout/test_route_iterations.py` checks the transcript against
both logs.

**Job.** `state: timeout` after 28,808 s, `retry_count: 1`, script exit 143,
partial outputs only. `layout/run.sh` never reached its own recording, so
there is no `par.json`, `par.err`, `inputs.sha256` or `tool-versions.txt`; the
netlist and view hashes above are those of the archived commit, not read back
from the job. There are two logs per stage because the job ran twice; the
collected files do not say why it was retried. Both route logs report the
same final violation count for every iteration completed in both logs.

**Stages.** Floorplan, place and CTS completed; route was cut off.

**Global routing:** total overflow 0 (demand 25.57 % of resource).
**Macro terminals off the routing grid:** 0 (`DRT-0418`).

**First `detailed_route` call.** Both logs reached 0 violations after
iteration 16 (the 17th iteration), in about 35 minutes (`DRT-0501` reports
2,028 s and 2,120 s). Iterations 0–11 were optimization, 12–15 were
`guides tiles`, and 16 was `stubborn tiles`.

**Antenna repair.** OpenROAD found 654 violating nets (1,088 pins), inserted
3,397 diodes, and globally re-routed 654 nets.

**Second `detailed_route` call.** The shorter log ends at 90% of iteration 9
(the 10th iteration) with 57,866 violations. The longer log reports 52,816
after iteration 10 and at its last progress point, 40% of iteration 11
(the 12th iteration).

The counts below come from each completed iteration's `DRT-0199` line or the
last progress line at the cutoff. A dash means the log ends before that
iteration starts.

| Iteration (zero-based) | First call, both logs | Second call, `a36c9c24…` | Second call, `d0d9f0e4…` |
|---|---:|---:|---:|
| 0 | 81,730 | 93,700 | 93,700 |
| 1 | 62,750 | 74,887 | 74,887 |
| 2 | 59,491 | 72,124 | 72,124 |
| 3 | 12,510 | 62,583 | 62,583 |
| 4 | 2,875 | 59,993 | 59,993 |
| 5 | 1,385 | 59,509 | 59,509 |
| 6 | 999 | 59,243 | 59,243 |
| 7 | 778 | 59,057 | 59,057 |
| 8 | 616 | 58,749 | 58,749 |
| 9 | 465 | 57,866 at 90% | 56,323 |
| 10 | 191 | — | 52,816 |
| 11 | 91 | — | 52,816 at 40% |
| 12 | 72 | — | — |
| 13 | 21 | — | — |
| 14 | 11 | — | — |
| 15 | 11 | — | — |
| 16 | 0 | — | — |

**Open nets:** not reported. The routing-completeness and antenna checks come
after the second call.

**Supplies:** no `PDN-0189` in any stage log (the earlier records' unconnected
macro supply pins). Each floorplan log carries 41 `PDN-0110` warnings, "No via
inserted between met4 and met5", all on `VSS`. Whether every supply pin is
connected in a routed result is not established, because there is none.

## Compared with `20261224-track-aligned-origins`

That run was stopped with 108,986 violations after its first iteration and
80,336 after its second. The same two points here are 81,730 and 62,750, and
the first call went on to 0. **Design-rule errors improved; open nets were
reported by neither run.** The comparison is confounded: OpenROAD changed
(`26Q3-1510-g6cb3f2b704` to `26Q4-1310-g98c6045c72`), threads went from 2 to
32, and the levers above are bundled. The netlist is the same.

## What this does not establish

- No routed database was written, so the 0 violations is the router's own
  count at the end of its first call, on a layout that no file holds. It is
  not a `klt drc` result.
- The second call's failure was not diagnosed. The logs show that it ends far
  from converged, not why.
- No timing, antenna-clean, LVS or open-net result.

The next run is
[`20261229-spot-no-antenna-reroute`](../20261229-spot-no-antenna-reroute/NOTES.md).
