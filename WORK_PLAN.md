# Work Plan

Roadmap generated from GitHub label state by the Guide triage agent. Only the
region between the markers is machine-generated.

<!-- guide:plan-body:start -->
_Generated: 2026-12-28T21:48:34Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#43**: T1 item 2 (layout): routed npu_top GDS from a committed klt place-and-route flow with the four OpenRAM macros placed *(held)*

## Important

`loom:important`; taken before unlabelled work.

- **#46**: T1 item 5 (corner verification): klt functional-verification of the bit-exact suite plus multi-corner klt sta at 50 MHz *(held)*
- **#264**: Measure timing-driven synthesis of the unchanged NPU RTL at 50 MHz

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#264**: Measure timing-driven synthesis of the unchanged NPU RTL at 50 MHz
- **#265**: STATUS.DONE: a write in the done_set cycle can lose DONE, or leave it set after SOFT_RESET or START
- **#266**: Tests never issue a partial SEL write
- **#267**: Tests never vary bank roles or result placement at ARRAY_N=4
- **#268**: Tests do not observe register reset values, BIAS readback/isolation, large offsets or STB without CYC
- **#270**: Tests do not check that SRAM read data is held until the next enabled read

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#272**: fix(rtl): give SOFT_RESET and START precedence over DONE, and DONE over the STATUS RW1C write (#265)
- **#273**: test: cover N=4 bank roles and result overlap boundaries
- **#275**: test(verification): check SRAM bank read data is held until the next enabled read
- **#276**: test: verify register reset, offset bounds and Wishbone strobes

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

_None._

## Proposed

Issues carrying `loom:curated`.

- **#4**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)* *(held)*
- **#43**: T1 item 2 (layout): routed npu_top GDS from a committed klt place-and-route flow with the four OpenRAM macros placed *(curated)* *(held)*
- **#46**: T1 item 5 (corner verification): klt functional-verification of the bit-exact suite plus multi-corner klt sta at 50 MHz *(curated)* *(held)*
- **#264**: Measure timing-driven synthesis of the unchanged NPU RTL at 50 MHz *(curated)*
- **#265**: STATUS.DONE: a write in the done_set cycle can lose DONE, or leave it set after SOFT_RESET or START *(curated)*
- **#266**: Tests never issue a partial SEL write *(curated)*
- **#267**: Tests never vary bank roles or result placement at ARRAY_N=4 *(curated)*
- **#268**: Tests do not observe register reset values, BIAS readback/isolation, large offsets or STB without CYC *(curated)*
- **#270**: Tests do not check that SRAM read data is held until the next enabled read *(curated)*

## Proposed (Architect / Hermit)

_None._

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 2 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 6 |
| Held, no other bucket | 7 |
| PRs awaiting review | 4 |
| Approved PRs awaiting merge | 0 |
| Curated | 9 |
| Architect / Hermit proposals | 0 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
