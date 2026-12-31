# Work Log

Chronological record of merged PRs and closed issues. Maintained by the Guide
triage agent; entries are grouped by date, newest first.

## Entries

## Archives

- [2026-10](work_log/WORK_LOG_2026-10.md)

### 2026-12-30

- **PR #306**: refactor(verification): compute record source paths once (#302)
- **PR #307**: Inline environment lookups in the verification runner
- **PR #303**: Use the pinned smoke library and corner for every counter-flow stage
- **PR #305**: Share signed tile decoding in the bit-exact tests
- **PR #304**: refactor(layout): pass both Spot output paths directly in the submit command
- **PR #301**: Record 20 ns post-layout SDF failures at SS and FF (#47)
- **PR #300**: feat: verify structural power delivery on the routed NPU
- **PR #299**: T1 item 8: characterization report for the routed 8 x 8 npu_top
- **PR #298**: T1 item 4: LVS match of the routed npu_top with power connectivity (#45)
- **PR #297**: Record post-route corner timing and current bit-exact evidence
- **PR #296**: chore(layout): record routed DRC violations and verify their provenance
- **PR #293**: chore(layout): reproduce the routed npu_top stream and attest T1 item 2
- **PR #292**: chore(layout): first routed npu_top GDS (attempt 3, #43)
- **Issue #302** (closed): Compute verification record source paths once for hashes and Git provenance
- **Issue #280** (closed): Inline the verification runner’s pass-through env helper
- **Issue #295** (closed): Use the pinned smoke library and corner for every counter-flow stage
- **Issue #279** (closed): Share signed tile decoding in the bit-exact tests
- **Issue #284** (closed): Pass both Spot output paths directly in the submit command
- **Issue #47** (closed): T1 item 7 (post-layout): SDF-annotated klt functional-verification on the post-route npu_top netlist
- **Issue #50** (closed): T1 item 11 (power delivery): klt erc supply spec for routed npu_top, PDN with tap cells, power_connectivity match
- **Issue #48** (closed): T1 item 8 (characterization): measurements/characterization.md with Fmax, area and power per corner
- **Issue #45** (closed): T1 item 4 (LVS clean): klt lvs of routed npu_top against the post-route netlist, with power_connectivity evaluated
- **Issue #46** (closed): T1 item 5 (corner verification): klt functional-verification of the bit-exact suite plus multi-corner klt sta at 50 MHz
- **Issue #43** (closed): T1 item 2 (layout): routed npu_top GDS from a committed klt place-and-route flow with the four OpenRAM macros placed

### 2026-12-29

- **PR #286**: measure(synth): adders and preplacement repair together at 20 ns
- **PR #289**: fix(layout): honor prior Spot launch receipts on retry
- **Issue #278** (closed): Synthesize the NPU with arithmetic.adders and preplacement_repair together and time it
- **PR #288**: docs(layout): record 12 more Spot capacity refusals for attempt 3
- **PR #287**: fix(layout): widen the channel at the SRAM routing bottleneck
- **PR #274**: test: cover partial SEL writes and SRAM bank read hold
- **PR #285**: chore(layout): record attempt 1 routing result and stage a no-re-route attempt
- **PR #282**: measure(synth): timing-driven synthesis of the unchanged NPU RTL at 20 ns (#264)
- **PR #273**: test: cover N=4 bank roles and result overlap boundaries
- **PR #283**: Fix immediate tile restart after soft or pin reset
- **PR #272**: fix(rtl): give SOFT_RESET and START precedence over DONE, and DONE over the STATUS RW1C write (#265)
- **PR #276**: test: verify register reset, offset bounds and Wishbone strobes
- **Issue #266** (closed): Tests never issue a partial SEL write
- **Issue #264** (closed): Measure timing-driven synthesis of the unchanged NPU RTL at 50 MHz
- **Issue #267** (closed): Tests never vary bank roles or result placement at ARRAY_N=4
- **Issue #281** (closed): A START soon after SOFT_RESET or rst during a run returns wrong results
- **Issue #265** (closed): STATUS.DONE: a write in the done_set cycle can lose DONE, or leave it set after SOFT_RESET or START
- **Issue #268** (closed): Tests do not observe register reset values, BIAS readback/isolation, large offsets or STB without CYC

### 2026-12-28

- **PR #275**: test(verification): check SRAM bank read data is held until the next enabled read
- **Issue #270** (closed): Tests do not check that SRAM read data is held until the next enabled read
- **PR #271**: test(verification): make test_k_extremes outputs depend on the accumulation
- **PR #263**: feat(layout): power the SRAM macros on klt 0.10.14 and run the route on Spot
- **PR #262**: fix(verification): let check_mutation_gl.sh take another netlist's models and defines (#261)
- **Issue #269** (closed): test_k_extremes: the bias hides the accumulation it is meant to check
- **Issue #261** (closed): check_mutation_gl.sh: cell and macro model files are hard-coded, so it cannot check another netlist

### 2026-12-25

- **PR #257**: docs(sram): DRC/LVS baseline for the pinned 4 KB SRAM macro
- **PR #258**: Test loading the next tile while the array computes
- **PR #259**: docs(roadmap): record both December 24 runs as spent; no routing run is authorized
- **Issue #250** (closed): Record a standalone DRC and LVS baseline for the pinned 4 KB SRAM macro
- **Issue #252** (closed): Test loading the next tile while the array computes: the suite never overlaps host fill and compute
- **Issue #253** (closed): ROADMAP says a routing run is in flight and authorized; both December 24 runs are recorded and spent
- **PR #255**: Time the netlist at tt/ss/ff and explain the paths that miss 20 ns
- **Issue #251** (closed): Time the current netlist at the slow corner and explain the control-to-array and control-to-requantizer paths that miss 20 ns

### 2026-12-24

- **PR #248**: layout: track-aligned SRAM origins on two threads; detailed routing completes two iterations, not routed (r49-w05)
- **PR #247**: feat(layout): move west SRAM banks north and record the routing run
- **PR #245**: docs(roadmap): bring the routing status up to the operator rulings
- **Issue #243** (closed): ROADMAP's #43 'Blocked and waiting' section is two operator rulings out of date
- **PR #239**: chore(layout): widen the west SRAM channel to eight GCell rows and record the retry

### 2026-12-23

- **Issue #152** (closed): README status lines are stale: say where the block is and re-attest T1 item 10

### 2026-12-21

- **PR #237**: docs: refresh the roadmap to 2026-12-21
- **PR #236**: chore(layout): pin klt 0.10.8 and record the blocked routing retry

### 2026-12-20

- **PR #234**: docs(layout): record macro keep-out run; overflow up 3,229 to 3,366

### 2026-12-19

- **PR #111**: layout: record sandwich floorplan attempt (not routed, GRT-0116)

### 2026-12-17

- **PR #232**: Bump Repo Skills 0.26.1 -> 0.29.20

### 2026-12-07

- **PR #230**: docs: derive functional-verification recipe version from pin
- **Issue #229** (closed): Read the functional-verification recipe’s klt version from the toolchain pin

### 2026-12-03

- **PR #226**: fix: resolve current netlist once in layout and STA runners
- **PR #224**: perf: reuse the golden workload accumulator for requantization
- **Issue #225** (closed): Resolve the netlist once per layout or STA run so the record names the staged input
- **Issue #222** (closed): Reuse the golden workload accumulator when choosing the output shift

### 2026-12-02

- **PR #204**: docs: record decision not to adopt the weight-streaming MVM architecture

### 2026-11-29

- **PR #217**: chore: resync installed Loom surfaces

### 2026-11-20

- **PR #213**: build: pin klt 0.9.2 and record wider-channel routing overflow
- **Issue #211** (closed): Bump the klayout-tools pin 0.9.1 -> 0.9.2 and record a per-region overflow baseline of the current floorplan

### 2026-11-18

- **PR #207**: ci: make check-all.sh the single source of the verification gate's commands
- **Issue #206** (closed): Make check-all.sh the sole source of the verification gate's commands; CI calls it per group

### 2026-11-17

- **PR #202**: docs: drop hand-maintained step count from check-all.sh header
- **PR #200**: fix: assert check-all.sh header line citations in the parity test
- **Issue #201** (closed): check-all.sh header's prose step count ("eleven steps") is still hand-maintained
- **Issue #198** (closed): check-all.sh header cites stale verification.yml line numbers (4 steps, off by 14)
- **PR #197**: test: run check_workflows.py in the local gate, drop the regex name: scan
- **Issue #194** (closed): Remove regex name: scan in test_check_all_parity.py: duplicates check_workflows.py

### 2026-11-15

- **PR #192**: test(verification): scan signoff.yml name: keys and name the file a finding comes from
- **Issue #190** (closed): Extend the name:-quoting guard to signoff.yml (local gate only; CI already covers it)
- **PR #189**: test(verification): scan every name: key and make the errexit guard sign-aware
- **PR #188**: fix(ci): workflow shape checker rejects non-mapping documents and duplicate keys
- **Issue #185** (closed): check_workflows.py accepts two workflow inputs that may still fail startup: duplicate keys and a non-mapping document
- **Issue #182** (closed): test_check_all_parity.py's structural guards are narrower than they claim: a '- name:'-only YAML check, and an errexit matcher that misses 'set -euo'
- **PR #184**: fix(ci): cross-workflow parse check keeps a startup-failed workflow red
- **PR #181**: fix: stage the mutation control's temp tree from the shared file list
- **PR #179**: refactor(rtl): delete the dead AW and OW localparams and re-attest item 1
- **PR #178**: fix: pin check-all.sh cwd, qualify the gate wording, add a verification.yml parity test
- **PR #176**: docs: use per-run mktemp dirs instead of fixed /tmp paths in verification/README.md
- **Issue #180** (closed): CI gate reports green when a workflow fails to start: verification.yml's three checks vanished from a PR head and wait-checks said GREEN
- **Issue #174** (closed): check_mutation.sh stages the temp tree by glob but compiles from the shared list — the two can disagree silently
- **Issue #173** (closed): verification/README.md fv example command fails on a clean host and clobbers concurrent runs (-o /tmp/fv151)
- **Issue #168** (closed): verification/check-all.sh: pin cwd to the repo root, qualify the full-gate wording, and add a drift check against verification.yml
- **Issue #157** (closed): Two more zero-reference localparams: AW in npu_ctrl.v and OW in npu_host.v
- **PR #158**: refactor(rtl): delete the dead LATENCY localparam and measure REQ_LAT against the real requantizer pipeline
- **Issue #149** (closed): Remove the dead LATENCY localparam in npu_requant.v: the requantizer pipeline depth is spelled three ways, one of them unreachable
- **PR #156**: refactor: source the RTL file set and the mutation verdict from two libraries
- **Issue #146** (closed): Deduplicate the RTL source list and the mutation-control verdict: four hand-synced copies across rtl/ and verification/
- **PR #170**: test(verification): deduplicate tile setup — retrofit test_reset_mid_run onto load_tile, hoist pack_a/pack_b imports
- **Issue #160** (closed): Deduplicate tile setup in test_bitexact.py: test_reset_mid_run hand-rolls load_tile, and pack_a/pack_b is imported locally four times
- **PR #172**: test(verification): pin NPU_SEED in the fv request and record a reproducible 14/14 envelope
- **Issue #162** (closed): Pin NPU_SEED in functional-verification-request.json so the random test is reproducible from committed evidence
- **PR #169**: fix: record repo-relative config path and validate --macro-config before destructive rm in sram setup
- **Issue #164** (closed): flow/sram/setup.sh: --config record path is hardcoded and --macro-config validates late
- **PR #167**: build: make pnpm check:ci run the full CI gate via verification/check-all.sh
- **Issue #163** (closed): package.json check:all / check:ci are named for the full gate but run 2 of CI's 8 steps, skipping both negative controls
- **PR #150**: docs: roadmap as of 2026-11-13

### 2026-11-14

- **PR #166**: feat: record a pre-route tt STA read of npu_top through the SRAM macro at 20 ns
- **Issue #154** (closed): Record a pre-route klt sta read at tt through the SRAM macro on the 20261111 netlist
- **PR #159**: flow/sram: generate ss/ff Liberty for the 4 KB macro and pin with caveats
- **Issue #153** (closed): Attempt slow- and fast-corner Liberty views for the pinned 4 KB OpenRAM macro (spec gaps G1, G2)
- **PR #148**: ci: read the item-10 attestation path from the manifest, not a literal
- **Issue #144** (closed): Remove the second item-10 citation: signoff.yml hard-codes an attestation path the manifest already names
- **PR #161**: test(verification): record a 14-test klt functional-verification envelope at ARRAY_N=8
- **Issue #151** (closed): Re-run the klt functional-verification envelope on the 14-test bit-exact suite
- **PR #147**: docs: state the verification stamp set as a rule, not a file list
- **Issue #145** (closed): Remove the stamp-list file enumeration in verification/README.md: a copy of the directory listing that has drifted twice

### 2026-11-13

- **PR #140**: chore: point the record-log negation at records/ and drop the dead sim rules
- **Issue #136** (closed): Remove dead sim/ and flow/*/reports rules from .gitignore: the record-log negation matches no path, so record logs are silently untracked
- **PR #139**: test(gl): record a 14/14 gate-level run on the 20261111 netlist
- **Issue #134** (closed): Gate-level record on the 20261111 netlist predates the bus-error, SOFT_RESET and irq tests
- **PR #137**: docs(manifests): make the re-attestation -o examples placeholders
- **Issue #135** (closed): docs(signoff): item-9 re-attestation example in manifests/README.md names a superseded envelope
- **PR #130**: refactor(flow): source one shared runner preamble instead of two copies
- **Issue #127** (closed): Deduplicate the pin-check and record preamble copied between flow/smoke/run.sh and layout/run.sh (the copies have drifted)
- **PR #131**: fix(verification): exclude skipped cases from the recorded test count
- **Issue #128** (closed): runner.py records tests=14 for a --testcase-filtered run that ran 3
- **PR #129**: test(verification): cover bus-error, SOFT_RESET and irq; drop dead bench items
- **Issue #124** (closed): Use or remove the uncalled Wishbone-ERR, SOFT_RESET and IRQ_EN helpers in npu_bench.py
- **PR #133**: layout,verify: resolve the netlist from synth-request.json and record the gate-level run on it
- **Issue #121** (closed): Stop consuming the superseded 20261027 netlist: layout and gate-level runs bypass the attested 20261111 record
- **Issue #132** (closed): manifests/attestations/item-1.json is stale: it attests the superseded 20261027 netlist, not the 20261111 one its own inventory names
- **PR #126**: ci(signoff): read the klt pin from flow/toolchain.json
- **Issue #125** (closed): Remove the second klt pin: signoff.yml carries a hand-synced KLT_VERSION copy of flow/toolchain.json
- **PR #123**: chore(rtl): delete print-only tb_macro_wrapper.v, keep its recorded result
- **Issue #117** (closed): Remove tb_macro_wrapper.v: print-only 512-word testbench superseded by gate-level run

### 2026-11-12

- **PR #118**: Bump Repo Skills 0.25.10 -> 0.26.1
- **PR #116**: refactor(rtl): remove hand-synced SRAM blackbox, use synthesize defines
- **Issue #101** (closed): Remove npu_sram_bank_bb.v: hand-synced copy of the macro wrapper, blocked on klt pin bump

### 2026-11-11

- **PR #114**: build: bump klt pin to 0.9.1 and unify on flow/toolchain.json
- **Issue #113** (closed): Bump the klayout-tools pin from 0.8.0 to the fleet version
- **PR #110**: layout: record macro pin-edge geometry as structural cause of routing congestion
- **PR #108**: layout: floorplan re-run on klt 0.9.1 with sourced counts; density worse, halo blocked by klt
- **PR #106**: layout: record four floorplan attempts, none routes (congestion counts not re-derived)
- **PR #105**: verify: gate-level run uses pinned OpenRAM macro Verilog, retire SRAM stand-in
- **Issue #104** (closed): Retire SRAM stand-in model: pinned macro Verilog now exists (#51 closed)
- **PR #92**: layout: add npu_top place-and-route request and runner with unrouted first record

### 2026-11-10

- **PR #100**: test: fold bank-window BIAS alias check into live bit-exact test
- **Issue #68** (closed): Remove orphaned test_bank_alias_bias.py: never run, duplicates test_bitexact and Bench
- **PR #95**: build: wire pnpm test/check scripts to the bit-exact verification runner
- **Issue #18** (closed): Remove vacuous package.json stub scripts (check:ci/check:all/test/lint always exit 0)

### 2026-11-07

- **PR #89**: feat(sram): generate and pin 1024x32 OpenRAM macro views
- **Issue #51** (closed): Generate and pin the 4 KB (1024x32) OpenRAM macro views: LEF, GDS, Verilog, Liberty
- **PR #87**: docs(flow): record cold re-run of setup.sh at final hash pins
- **Issue #74** (closed): Repo-local pinned fetch of sky130_fd_bd_sram cell views so OpenRAM runs without a worker change
- **PR #85**: Bump Repo Skills 0.25.1 -> 0.25.10

### 2026-11-06

- **PR #83**: verify: gate-level bit-exact run on the synthesized netlist with an SRAM stand-in
- **Issue #82** (closed): verification: run the bit-exact suite on the recorded sky130 gate-level netlist

### 2026-11-05

- **PR #79**: ci: run relocated-layout seam test in rtl-elaborate
- **Issue #78** (closed): CI never runs test_relocated_layout.py: wire it into rtl-elaborate
- **PR #77**: feat(flow): hash-pin OpenRAM toolchain wheels and libs.tech payload
- **Issue #76** (closed): Pin pip wheel hashes and ciel PDK payload hash for flow/sram/setup.sh
- **PR #75**: feat(flow): pinned repo-local OpenRAM toolchain and 16x32 probe run
- **Issue #8** (closed): Track the RTL, integer golden model and testbenches the ports pin

### 2026-10-31

- **PR #71**: Bump Repo Skills 0.24.7 -> 0.25.1

### 2026-10-30

- **Issue #35** (closed): Tag rtl-v0.1.0 once #12 shows bit-exactness
- **PR #67**: test(verification): record passing bit-exact runs at ARRAY_N=4 and 8 on current rtl head
- **Issue #66** (closed): Re-run the bit-exact ledger (#12 suite) on current main so rtl-v0.1.0 can be tagged (#35)
- **PR #64**: build: parameterize harness RTL and PDK-seam directories for stamped ports
- **Issue #62** (closed): Parameterize the verification harness RTL and PDK-seam paths so stamped ports can run it

