# Host-lane probes before the Spot run

Four short `klt place-and-route` runs on the dispatch host (klt 0.10.14
through `uvx`, OpenROAD `26Q3-1510-g6cb3f2b704` from the pinned docker image,
two threads), made before the Spot job was spent. They are what chose the
request the Spot run carries. None of them routes: each stops at
`target_stage: floorplan`, except C0, which resumed to `place` so that a DEF
existed for klt's supply-pin contact check. Paths are scrubbed as the runner
scrubs them (`<repo>`, `<pdk-root>`). Each pair is the request the probe ran
and the envelope it produced; the `openroad-*-stdout.log.gz` files are the
stage logs beside them.

| Probe | Request difference from `20261224-track-aligned-origins` | `unconnected_supplies` | `macro_pg_pins` | Outcome |
|---|---|---:|---|---|
| A | `power.global_connections` for `vccd1`/`vssd1` only | 0 | unmeasured (no DEF at floorplan) | `PDN-0189` gone: the rules tie the rings to `VDD`/`VSS`. Nothing says metal reaches them. |
| B | A plus `macros[].pg_pin_stubs` | 0 | stubs: 4 drawn, 4 failed | Every `vccd1` stub is drawn; every `vssd1` stub fails: "no wiring of the pin's net on met3,met4 lies straight out from a boundary edge of the pin". |
| C0 | A plus `macros[].halo: 0`, resumed floorplan to place | 0 | **measured, `untouched: []`** | `pdngen` inserts a macro grid per bank; on the written DEF every macro supply pin is touched by wiring of its net. `warnings: []`. |
| D | the committed request, `target_stage: floorplan`, run with `--threads 2` | 0 | unmeasured | Macro grids inserted, `crossed_supplies` 0, `macro_pin_tracks` 0 of 500 off the grid, 41 `PDN-0110` warnings. |

## Why the halo and not the stubs

`vccd1` is the macro's outer ring: met3 along its south and north edges, met4
along its west and east edges, 1.74 µm wide. `vssd1` is a second ring 3.48 µm
inside the first, on the same two layers. A same-layer stub can reach the outer
ring from outside (B drew all four `vccd1` stubs) but cannot reach the inner one
without crossing the outer ring on the same layer, so all four `vssd1` stubs
failed. The inner ring is reachable only from above: a met4-to-met5 via stack
onto its met4 segments, which is what a macro PDN grid does. That is also how
the sky130hd reference PDN connects macros (`pdn.tcl`: a `-macro` grid with
`-halo {2.0 2.0 2.0 2.0}` and `add_pdn_connect -layers {met4 met5}`), and what
klt emits for a macro with `halo` once its supply pins are on nets. The earlier
halo records (`20261111-klt091-halo-*`, `PDN-0217`) failed for the missing
connection rule, which klt 0.10.14's docs now say reproduces for any macro whose
supply pins no `add_global_connection` rule matches.

The committed request uses `halo: 2.0`, the reference PDN's value, where C0
used 0; D shows the same macro grids at 2.0.

## The `PDN-0110` warnings

Each probe's floorplan log carries `PDN-0110` ("No via inserted") warnings;
none is an error and every probe's floorplan stage passed.

| Probe | `PDN-0110` | Where |
|---|---:|---|
| A, B | 5 | met4-to-met5 on `VSS`, just below bank 1's south edge: the five every record since `20261224-west-banks-north` has had. |
| C0 (halo 0) | 5 + 149 | the same five, plus met3-to-met4 on `VDD` where a met4 strap meets each bank's `vccd1` met3 ring at its south or north edge: pdngen finds a region 0.02 µm tall there, where the macro's own met4 obstruction leaves no room for a via. |
| D (halo 2.0) | 41 | all met4-to-met5 on `VSS`, and all around bank 0: 19 in its south halo band and 22 in its north one, where a `VSS` met5 strap crosses the band in which the met4 straps stop. No met3-to-met4 warning, and the five below bank 1 are gone. |

The rings are reached by the met4-to-met5 stacks, not by those vias: C0's DEF
shows every macro supply pin touched (`untouched: []`) with its 149 warnings
present.

## What this does not establish

- That the connection survives OpenROAD `26Q4-1310-g98c6045c72`, the build on
  the Spot image the real run uses; the probes ran on `26Q3-1510`.
- Anything about routing. No probe reached the route stage.
- That a pin touched by its net is powered: klt's check does not follow the
  net back to a supply.
