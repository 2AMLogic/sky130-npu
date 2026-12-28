# Macro supply pins connected, sky130hd routing settings, on Spot: the run in flight

**Status: submitted and running when this was written.** The job
`rs-20261228T061848Z-f4c2861f-s00` was launched on the Spot batch fleet at
2026-12-28 06:36:07 UTC on an `m6i.8xlarge` (32 vCPU) with an eight-hour cap.
Nothing in this record yet says whether the block routes. The result section
at the end is filled in by whoever collects the job; until then every
"does not establish" below stands.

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

To be written from the collected job. Until then this record establishes
only what the host probes establish: that at floorplan and placement, on
OpenROAD `26Q3-1510` on the dispatch host, the macro supply pins are on nets
and touched by their net's wiring, with every macro pin on the routing grid.
