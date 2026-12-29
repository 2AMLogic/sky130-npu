# 0007: STATUS events on one edge: reset and a new operation over DONE, DONE over RW1C

Status: accepted on merge. Clarifies spec section 6; relaxes nothing.

## Problem

`DONE` is set by the block, `SOFT_RESET` and `START` are host writes, and
`STATUS` is `RW1C`. Any of them can take effect on the same clock edge, and
section 6 did not say which wins. A completion is a one-cycle event, so the
edge that records it is the only one a collision can land on: a `STATUS.DONE`
write accepted on that edge, or a `CTRL` write whose registered `SOFT_RESET` or
`START` pulse falls there (issue #265).

At `0cfdfbb9` the RTL let the `RW1C` write win over the completion, and the
completion win over the reset and the new operation. Measured on `npu_top`
with Icarus 13.0 at `ARRAY_N` 4 and 8, with `IRQ_EN` set:

| Effective at the edge that records the completion | `STATUS` | `irq` |
|---|---|---|
| host writes 1 to `STATUS.DONE` | `0x000` | low |
| `CTRL.SOFT_RESET` | `0x002` | high |
| valid `CTRL.START` | `0x003` | high |

A lost completion hangs a polling driver. A completion that outlives its reset
or its tile reads as a block that finished when it did not. A handler writing
`0x6` to clear `DONE` and `ERR` together as the running tile ends lost the
`DONE`.

## Options

| Option | Assessment |
|---|---|
| Reset and new operation over `DONE`; `DONE` over `RW1C` | Chosen. Consistent with what section 6 already says: `SOFT_RESET` clears `STATUS`, an accepted `START` begins a new operation, and `RW1C` clears a bit the host has read. The host cannot have read a completion that arrives with its own write. |
| `DONE` over everything, `SOFT_RESET` and `START` included | Rejected. `SOFT_RESET` must clear `STATUS`, and the previous operation's `DONE` must not stand into the next one. |
| `RW1C` over `DONE`; drivers poll instead | Rejected. The event is lost before any driver can act, and nothing in the bus protocol tells the host that its write collided. |

## Decision

When several `STATUS` events land on one clock edge, the result is, highest
first:

1. `SOFT_RESET`, and the clear that comes with a `START` taken while idle
   (accepted, or rejected for its configuration), clear `DONE` and `ERR`, a
   completion arriving on that same edge included.
2. A completion arriving on that edge sets `DONE` and survives a `STATUS`
   write: `RW1C` clears only what was already set.
3. An error reported by a `START` stands over the clear that comes with it:
   for `ERR` and `ERR_CODE`, this ranks above rule 1.

The register layout, the `ERR_CODE` values and the `irq` gate are unchanged.
`PERF_CYCLES` is cleared by `SOFT_RESET` and by an accepted `START` (not a
rejected one) on its own, independently of `STATUS`, as before.

## Consequences

- A `STATUS.DONE` write in the cycle the block sets `DONE` leaves `DONE` set
  and, when `IRQ_EN` is set, `irq` high; a later ordinary clear removes it.
- A driver that issues `SOFT_RESET` or `START` in the last cycle of a tile has
  given up that tile's `DONE`, and must not also wait for it.
- `test_done_set_beats_status_w1c`, `test_soft_reset_beats_done_set` and
  `test_start_beats_done_set` hold each case at both array sizes. All three
  fail on the RTL before the fix and pass after it. They read `done_set` and
  the controller state, so they skip on a netlist run.
