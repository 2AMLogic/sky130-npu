"""Bit-exact tests of ``npu_top`` against the integer golden model.

Every output byte is compared with ``==``; there is no tolerance anywhere.
Directed workloads are compared to the committed ``expected_out.hex`` and to a
live ``golden.gemm_int8`` call (the live call guards the vectors themselves).
Utilization is recorded per workload, labelled ``simulated``.

Env: ``ARRAY_N`` (4 or 8, set by the runner), ``NPU_SEED`` (random-test seed,
printed and recorded), ``NPU_RANDOM_RUNS`` (random GEMM count, default 8),
``NPU_NETLIST`` (``1`` on a netlist run: the RTL-only tests below, the requantizer
seam check and the status-precedence tests, skip).
"""

import os
import random
import sys
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer
from cocotb.utils import get_sim_time

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import npu_bench as nb  # noqa: E402
from verification.golden import gemm_int8, pack_a, pack_b, requantize  # noqa: E402

SEED = int(os.environ.get("NPU_SEED", random.SystemRandom().getrandbits(32)))
RANDOM_RUNS = int(os.environ.get("NPU_RANDOM_RUNS", "8"))
# The gate-level run synthesizes the hierarchy away: there is no ``u_ctrl``
# instance to read a localparam from. The runner flags those runs with
# ``NPU_NETLIST=1``, and the tests that read the behavioral hierarchy -- the
# seam check below (``u_ctrl.REQ_LAT``) and the status-precedence tests
# (``done_set`` and ``u_ctrl``'s state) -- skip themselves there (cocotb records
# the skip in the results XML and the ledger counts only the cases that executed).
GATE_LEVEL = os.environ.get("NPU_NETLIST") == "1"
print(f"NPU_SEED={SEED}")
nb.record_result("seed", SEED)


def first_mismatch(got, want):
    for i, (g, w) in enumerate(zip(got, want)):
        if g != w:
            return i, g, w
    return None


def check(got, want, what):
    """Zero-tolerance matrix compare; fails with the first differing element."""
    assert len(got) == len(want), f"{what}: {len(got)} rows, want {len(want)}"
    for r, (g, w) in enumerate(zip(got, want)):
        mm = first_mismatch(g, w)
        assert mm is None, f"{what}: row {r} col {mm[0]} got {mm[1]} want {mm[2]}"


async def setup(dut):
    bench = nb.Bench(dut)
    await bench.start_clock()
    await bench.reset()
    return bench


async def check_cap_regs(bench):
    assert await bench.read(nb.ID) == 0x4E505530
    cap = await bench.read(nb.CAP)
    assert cap & 0xFF == bench.n, f"CAP.ARRAY_N {cap & 0xFF}"


async def run_workload(dut, wid):
    bench = await setup(dut)
    await check_cap_regs(bench)
    p, a, b, bias, exp = nb.load_workload(wid)
    m, k, n = p["M"], p["K"], p["N"]
    _, live = gemm_int8(a, b, bias, p["mult"], p["shift"], p["relu"])
    check(live, exp, f"{wid}: golden vs committed vectors")
    out, cycles = await bench.run_gemm(a, b, bias, p["mult"], p["shift"], p["relu"])
    check(out, exp, f"{wid} vs expected_out.hex")
    check(out, live, f"{wid} vs live golden")
    nb.record_result(f"workload:{wid}", {
        "array_n": bench.n, "M": m, "K": k, "N": n,
        "perf_cycles": cycles,
        "u_array": nb.utilization(m, k, n, cycles, bench.n),
        "mismatches": 0, "basis": "simulated",
    })


@cocotb.test()
async def test_workload_mm_smoke(dut):
    await run_workload(dut, "mm-smoke")


@cocotb.test()
async def test_workload_mm_fc(dut):
    await run_workload(dut, "mm-fc")


@cocotb.test()
async def test_workload_conv_3x3_a(dut):
    await run_workload(dut, "conv-3x3-a")


@cocotb.test()
async def test_workload_conv_3x3_edge(dut):
    await run_workload(dut, "conv-3x3-edge")


async def gemm_vs_golden(bench, a, b, bias, mult, shift, relu, what):
    out, _ = await bench.run_gemm(a, b, bias, mult, shift, relu)
    _, want = gemm_int8(a, b, bias, mult, shift, relu)
    check(out, want, what)


@cocotb.test()
async def test_requant_edges(dut):
    """Ties, saturation both ways, ReLU on/off, shift 0 and 47 (spec 3.2)."""
    bench = await setup(dut)
    n = bench.n
    # (t, mult, shift, relu): spec 3.2 worked examples plus neighbours.
    cases = [
        (100, 1, 1, 0), (3, 1, 1, 0), (-3, 1, 1, 0), (-1, 1, 1, 0), (1, 1, 1, 0),
        (5, 3, 2, 0), (-5, 3, 2, 0), (1000, 40000, 20, 0),
        (10000, 1, 4, 0), (-10000, 1, 4, 0), (-10000, 1, 4, 1), (10000, 1, 4, 1),
        (2, 1, 2, 0), (-2, 1, 2, 0), (6, 1, 2, 0), (-6, 1, 2, 0),
        (127, 1, 0, 0), (128, 1, 0, 0), (-128, 1, 0, 0), (-129, 1, 0, 0),
        (0, 65535, 47, 0), (2**30 - 1, 65535, 0, 0), (-2**30, 65535, 0, 0),
        (2**30 - 1, 65535, 47, 0), (-2**30, 65535, 47, 0),
        (2**30 - 1, 65535, 47, 1), (-2**30, 65535, 0, 1),
        (2**30 - 1, 0, 0, 0), (12345, 65535, 30, 0), (-12345, 65535, 30, 0),
    ]
    a = [[0] * 1 for _ in range(n)]
    b = [[0] * n]
    for t, mult, shift, relu in cases:
        # K=1, A=B=0 so acc=0 and the requantizer sees exactly t = bias.
        what = f"requant t={t} mult={mult} shift={shift} relu={relu}"
        bias = [t] * n
        out, _ = await bench.run_gemm(a, b, bias, mult, shift, relu)
        _, want = gemm_int8(a, b, bias, mult, shift, relu)
        check(out, want, what)
        scalar = requantize(t, mult, shift, relu)
        assert all(v == scalar for row in out for v in row), f"{what}: != {scalar}"


def accumulation_tile(rng, n, k):
    """Operands and bias whose outputs at mult=65535, shift=29 track the sum.

    Every operand magnitude is in [100, 127] and every step of output column c
    has sign ``sign[c]``, so each step adds 10000..16129: more than one output
    LSB (about 8192). The bias cancels the mid-range sum, leaving at most
    256 * 3065 < 2^20, which does not saturate.
    """
    sign = [rng.choice((-1, 1)) for _ in range(n)]
    step = [rng.choice((-1, 1)) for _ in range(k)]  # both signs in A and B
    a = [[step[i] * rng.randint(100, 127) for i in range(k)] for _ in range(n)]
    b = [[step[i] * s * rng.randint(100, 127) for s in sign] for i in range(k)]
    bias = [-s * k * 13064 for s in sign]
    return a, b, bias


def check_all_differ(want, other, what):
    """Sensitivity guard: every element of the two expectations must differ."""
    same = [(r, c) for r, row in enumerate(want)
            for c, v in enumerate(row) if v == other[r][c]]
    assert not same, f"{what}: insensitive at (row, col) {same}"


@cocotb.test()
async def test_k_extremes(dut):
    """K = 1 and K = K_MAX = 256, shift 0 and 47, extreme operand values."""
    bench = await setup(dut)
    n = bench.n
    rng = random.Random(SEED ^ 0xE57)
    for k in (1, 2, 255, 256):
        for shift in (0, 47):
            a = [[rng.choice((-128, 127, rng.randint(-128, 127))) for _ in range(k)]
                 for _ in range(n)]
            b = [[rng.choice((-128, 127, rng.randint(-128, 127))) for _ in range(n)]
                 for _ in range(k)]
            bias = [rng.randint(-2**30, 2**30 - 1) for _ in range(n)]
            await gemm_vs_golden(bench, a, b, bias, 65535, shift, 0,
                                 f"K={k} shift={shift}")
    # The random biases above dwarf the accumulator, so those outputs do not
    # depend on it. These cases do, for every seed (K=256 included).
    for k in (1, 2, 255, 256):
        a, b, bias = accumulation_tile(rng, n, k)
        _, want = gemm_int8(a, b, bias, 65535, 29, 0)
        zero_a = [[0] * k for _ in range(n)]
        check_all_differ(want, gemm_int8(zero_a, b, bias, 65535, 29, 0)[1],
                         f"K={k} vs A all zero")
        if k > 1:
            short = gemm_int8([row[:-1] for row in a], b[:-1], bias, 65535, 29, 0)[1]
            check_all_differ(want, short, f"K={k} vs first {k - 1} steps")
        await gemm_vs_golden(bench, a, b, bias, 65535, 29, 0, f"K={k} accumulation")
    # all -128 x -128 at K=256: the largest accumulator magnitude (2^22).
    a = [[-128] * 256 for _ in range(n)]
    b = [[-128] * n for _ in range(256)]
    await gemm_vs_golden(bench, a, b, [0] * n, 1, 16, 0, "K=256 all -128")
    await gemm_vs_golden(bench, a, b, [0] * n, 1, 0, 1, "K=256 all -128 shift 0")


@cocotb.test()
async def test_back_to_back(dut):
    """Two tiles with START issued right after the first DONE, different offsets."""
    bench = await setup(dut)
    n, k = bench.n, 16
    rng = random.Random(SEED ^ 0xB2B)
    tiles = []
    for _ in range(2):
        a = [[rng.randint(-128, 127) for _ in range(k)] for _ in range(n)]
        b = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)]
        tiles.append((a, b))
    bias = [rng.randint(-5000, 5000) for _ in range(n)]
    await bench.set_bias(bias)
    for i, (a, b) in enumerate(tiles):
        await bench.store_bytes(0, i * k * n, pack_a(a, n))
        await bench.store_bytes(1, i * k * n, pack_b(b, n))
    out_bank, out_base = (2, 0) if n == 8 else (0, 2 * k * n)
    for i in range(2):
        await bench.configure(k, 0, 1, out_bank, i * k * n, i * k * n,
                              out_base + 4 * n * n * i, 3, 9, 0)
        await bench.start()
        st = await bench.wait_done()
        assert st & nb.ST_DONE and not st & nb.ST_ERR, f"tile {i}: STATUS={st:#x}"
        # no STATUS clear: the next START clears DONE itself (spec 6)
    for i, (a, b) in enumerate(tiles):
        raw = await bench.load_bytes(out_bank, out_base + 4 * n * n * i, n * n)
        got = [[nb.to_s8(raw[r * n + c]) for c in range(n)] for r in range(n)]
        _, want = gemm_int8(a, b, bias, 3, 9, 0)
        check(got, want, f"back-to-back tile {i}")


@cocotb.test()
async def test_reset_mid_run(dut):
    """rst while BUSY: idle afterwards, and a following tile is bit-exact."""
    bench = await setup(dut)
    n, k = bench.n, 64
    rng = random.Random(SEED ^ 0x7E5)
    a, b, bias, _ = await load_tile(bench, rng, k, 5, 8)
    await bench.start()
    await ClockCycles(dut.clk, 20)
    assert await bench.read(nb.STATUS) & nb.ST_BUSY, "expected BUSY before reset"
    await bench.reset()
    st = await bench.read(nb.STATUS)
    assert st == 0, f"STATUS after reset {st:#x}"
    await gemm_vs_golden(bench, a, b, bias, 5, 8, 0, "tile after reset mid-run")


@cocotb.test()
@cocotb.parametrize(reset=["soft", "pin"])
async def test_immediate_restart(dut, reset):
    """Abort a stream of ones and check the first tile after reset (issue #281)."""
    bench = await setup(dut)
    n, k = bench.n, 64
    lay = bench.layout(k)
    for bank in (lay["a_bank"], lay["b_bank"]):
        await bench.store_bytes(bank, 0, bytes([1]) * (k * n))
    # Every result byte must be written by the restarted tile.
    await bench.store_bytes(lay["out_bank"], lay["out_off"], bytes(n * n))
    await bench.configure(k, mult=1, shift=0, relu=0, **lay)
    await bench.start()
    await ClockCycles(dut.clk, 30)
    assert await bench.read(nb.STATUS) == nb.ST_BUSY

    if reset == "pin":
        await FallingEdge(dut.clk)
        dut.rst.value = 1
        await FallingEdge(dut.clk)
        dut.rst.value = 0
        # Start restoring configuration on the very first edge out of reset.
        banks = lay["a_bank"] | (lay["b_bank"] << 8) | (lay["out_bank"] << 16)
        await bench.write_now(nb.BANKS, banks)
        await bench.write(nb.K, 4)
        if lay["out_off"]:
            await bench.write(nb.OUT_OFF, lay["out_off"])
        await bench.write(nb.REQ_MULT, 1)
    else:
        await bench.write(nb.CTRL, nb.CTRL_SOFT_RESET)
        await bench.write(nb.K, 4)
    await bench.start()

    assert await bench.wait_done() == nb.ST_DONE
    out = await bench.load_bytes(lay["out_bank"], lay["out_off"], n * n)
    assert out == bytes([4]) * (n * n), f"{reset} reset, K=4: {out.hex(' ')}"


@cocotb.test()
async def test_errors_write_nothing(dut):
    """ERR_CODE 1..5; a rejected START leaves every bank unchanged (spec 6)."""
    bench = await setup(dut)
    n, k = bench.n, 8
    nbanks = 4 if n == 8 else 2
    rng = random.Random(SEED ^ 0xE44)
    a = [[rng.randint(-128, 127) for _ in range(k)] for _ in range(n)]
    b = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)]
    await bench.set_bias([0] * n)
    await bench.store_bytes(0, 0, pack_a(a, n))
    await bench.store_bytes(1, 0, pack_b(b, n))
    for bk in range(nbanks):  # sentinel over the whole snapshot window
        await bench.store_bytes(bk, 0, bytes([0xA5]) * 640)
    await bench.store_bytes(0, 0, pack_a(a, n))
    await bench.store_bytes(1, 0, pack_b(b, n))

    async def snapshot():
        return [await bench.load_bytes(bk, 0, 640) for bk in range(nbanks)]

    base = bench.layout(k)
    # (expected ERR_CODE, field overrides)
    cases = [
        (1, dict(k=0)),
        (1, dict(k=257)),
        (2, dict(a_off=1)),
        (2, dict(out_off=2)),
        (2, dict(b_bank=nbanks)),
        (2, dict(a_bank=1)),                       # A_BANK == B_BANK
        (2, dict(a_off=4096 if n == 8 else 2048)), # out of bank
        (3, dict(out_bank=0, out_off=0)),          # result overlaps A
        (3, dict(out_bank=1, out_off=0)),          # result overlaps B
        (4, dict(shift=48)),
        (4, dict(shift=63)),
    ]
    base_cfg = dict(k=k, mult=7, shift=4, relu=0, **base)
    before = await snapshot()
    for code, over in cases:
        cfg = {**base_cfg, **over}
        await bench.configure(**cfg)
        await bench.start()
        st = await bench.wait_done()
        assert st & nb.ST_ERR and not st & nb.ST_DONE, f"{over}: STATUS={st:#x}"
        assert (st >> 8) & 0xF == code, f"{over}: ERR_CODE {(st >> 8) & 0xF}, want {code}"
        await bench.write(nb.STATUS, nb.ST_ERR)
        assert await bench.read(nb.STATUS) == 0, f"{over}: ERR did not clear (RW1C)"
        assert await snapshot() == before, f"{over}: a bank was written on ERR"

    # code 5: START while BUSY; the running tile still completes bit-exactly.
    big = 64
    ab = [[rng.randint(-128, 127) for _ in range(big)] for _ in range(n)]
    bb = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(big)]
    await bench.store_bytes(0, 0, pack_a(ab, n))
    await bench.store_bytes(1, 0, pack_b(bb, n))
    await bench.set_bias([0] * n)  # after the loads: see npu_bench.run_gemm
    lay = bench.layout(big)
    await bench.configure(big, mult=7, shift=4, relu=0, **lay)
    await bench.start()
    await bench.start()
    st = await bench.read(nb.STATUS)
    assert st & nb.ST_BUSY, "tile should still be running"
    st = await bench.wait_done(mask=nb.ST_DONE)
    assert st & nb.ST_ERR and (st >> 8) & 0xF == 5, f"START while BUSY: STATUS={st:#x}"
    raw = await bench.load_bytes(lay["out_bank"], lay["out_off"], n * n)
    got = [[nb.to_s8(raw[r * n + c]) for c in range(n)] for r in range(n)]
    _, want = gemm_int8(ab, bb, [0] * n, 7, 4, 0)
    check(got, want, "tile running through START-while-BUSY")


@cocotb.test()
async def test_constrained_random(dut):
    """Random shapes, parameters and data within spec limits; seed recorded."""
    bench = await setup(dut)
    n = bench.n
    rng = random.Random(SEED)
    done = 0
    for i in range(RANDOM_RUNS):
        m = rng.randint(1, 2 * n + 3)
        nn = rng.randint(1, 2 * n + 3)
        k = rng.choice((1, rng.randint(1, 40), rng.randint(1, 40), 256 if i == 0 else 17))
        hi = rng.choice((3, 127))
        a = [[rng.randint(-hi - 1, hi) for _ in range(k)] for _ in range(m)]
        b = [[rng.randint(-hi - 1, hi) for _ in range(nn)] for _ in range(k)]
        span = rng.choice((100, 2**15, 2**30))
        bias = [rng.randint(-span, span - 1) for _ in range(nn)]
        mult = rng.choice((0, 1, 65535, rng.randint(0, 65535)))
        shift = rng.choice((0, 47, rng.randint(0, 47)))
        relu = rng.randint(0, 1)
        await gemm_vs_golden(
            bench, a, b, bias, mult, shift, relu,
            f"random #{i} seed={SEED} M={m} K={k} N={nn} mult={mult} shift={shift} relu={relu}")
        done += 1
    nb.record_result("random", {"seed": SEED, "gemms": done, "mismatches": 0,
                                "basis": "simulated"})


@cocotb.test()
async def test_bank_window_does_not_alias_bias(dut):
    """A bank-window write must not touch BIAS (spec 6 address map).

    BIAS lives at block offset 0x100..0x13C; a bank window starts at 0x1000 *
    (b + 1), so a bank write at offset 0x100 is a different address and must
    leave the BIAS registers alone. Checked in every bank at the neighbours of
    the BIAS range and at both of its ends; each bank word must also read back
    what was written.
    """
    bench = await setup(dut)
    n = bench.n
    nbanks = 4 if n == 8 else 2
    bias = [0x1000 + j for j in range(n)]
    await bench.set_bias(bias)
    for bank in range(nbanks):
        for k, off in enumerate((0x0FC, 0x100, 0x104, 0x13C, 0x140)):
            val = 0xEE000000 | (bank << 16) | (k << 8) | 0xA5
            await bench.write(bench.bank_addr(bank, off), val)
            got = await bench.read(bench.bank_addr(bank, off))
            assert got == val, (
                f"bank {bank} off {off:#x}: wrote {val:#010x}, read {got:#010x}")
            got = [await bench.read(nb.BIAS_BASE + 4 * j) for j in range(n)]
            assert got == bias, f"bank {bank} write at offset {off:#x} changed BIAS: {got}"


# --------------------------------------------------------- host-visible behaviours


@cocotb.test()
async def test_register_readback_and_reset(dut):
    """Exercise the implemented RW bits, then observe every section 6 reset value."""
    bench = await setup(dut)
    n = bench.n
    # Complete a tile so STATUS and PERF_CYCLES also have state to reset.
    bias = [0] * n
    await bench.set_bias(bias)
    for bank in (0, 1):
        await bench.store_bytes(bank, 0, bytes(n))
    await bench.configure(1, mult=1, shift=0, relu=0, **bench.layout(1))
    await bench.start()
    assert await bench.wait_done() == nb.ST_DONE
    await bench.write(nb.STATUS, nb.ST_ERR)  # RW1C, leaves DONE set

    rw_masks = {
        nb.CTRL: nb.CTRL_IRQ_EN, nb.K: 0x1FF, nb.BANKS: 0xFFFFFF,
        nb.A_OFF: 0xFFFFFFFF, nb.B_OFF: 0xFFFFFFFF, nb.OUT_OFF: 0xFFFFFFFF,
        nb.REQ_MULT: 0xFFFF, nb.REQ_CTRL: 0x13F,
    }
    for addr, mask in rw_masks.items():
        for pattern in (0xAAAAAAAA, 0x55555555, 0xFFFFFFFF):
            value = pattern & mask  # CTRL.START and SOFT_RESET stay low
            await bench.write(addr, value)
            got = await bench.read(addr)
            assert got == value, f"register {addr:#04x}: wrote {value:#010x}, read {got:#010x}"

    bias_addrs = [nb.BIAS_BASE + 4 * j for j in range(n)]
    for j in reversed(range(n)):
        pattern = 0xAAAAAAAA ^ j
        for value in (pattern, pattern ^ 0xFFFFFFFF, 0xFFFFFFFF):
            await bench.write(bias_addrs[j], value)
            bias[j] = value
            got = [await bench.read(addr) for addr in bias_addrs]
            assert got == bias, f"after BIAS[{j}] = {value:#010x}: read {got}, want {bias}"

    assert await bench.read(nb.STATUS) == nb.ST_DONE
    assert await bench.read(nb.PERF_CYCLES) > 0
    await bench.reset()
    # CAP bytes, MSB first: log2(K_MAX), log2(bank bytes), bank count, ARRAY_N.
    cap = 0x080B0204 if n == 4 else 0x080C0408
    reset_values = dict.fromkeys([*rw_masks, *bias_addrs, nb.STATUS, nb.PERF_CYCLES], 0)
    reset_values.update({nb.ID: 0x4E505530, nb.SPEC: 1, nb.CAP: cap})
    for addr, expected in reset_values.items():
        got = await bench.read(addr)
        assert got == expected, f"reset at {addr:#04x}: read {got:#010x}, want {expected:#010x}"


@cocotb.test()
async def test_far_offsets_write_nothing(dut):
    """Reject each out-of-bank address bit with ERR_CODE 2 before it can alias."""
    bench = await setup(dut)
    nbanks, size = (2, 2048) if bench.n == 4 else (4, 4096)
    # A stray tile has mult=0 and writes zeros. No later tile can restore
    # these sentinels, so one final comparison covers every word of every bank.
    sentinel = bytes([0xA5]) * size
    for bank in range(nbanks):
        await bench.store_bytes(bank, 0, sentinel)
    base = bench.layout(1)
    await bench.configure(1, mult=0, shift=0, relu=0, **base)
    for reg, offset in ((nb.A_OFF, base["a_off"]), (nb.B_OFF, base["b_off"]),
                        (nb.OUT_OFF, base["out_off"])):
        for bit in range(size.bit_length() - 1, 32):
            value = offset | (1 << bit)  # preserve a legal, aligned low address
            await bench.write(reg, value)
            await bench.start()
            status = await bench.wait_done()
            assert status == ((2 << 8) | nb.ST_ERR), (
                f"register {reg:#04x} = {value:#x}: STATUS {status:#x}, want ERR_CODE 2")
            await bench.write(nb.STATUS, nb.ST_ERR)
            assert await bench.read(nb.STATUS) == 0
        await bench.write(reg, offset)
    for bank in range(nbanks):
        got = await bench.load_bytes(bank, 0, size)
        assert got == sentinel, f"rejected offset changed bank {bank}"


@cocotb.test()
async def test_stb_without_cyc(dut):
    """A full-word write strobe outside a Wishbone cycle has no effect."""
    bench = await setup(dut)
    original = 0xA55A1234
    for addr in (nb.A_OFF, bench.bank_addr(0, 0x40)):
        await bench.write(addr, original)
        await FallingEdge(dut.clk)
        dut.wb_cyc_i.value = 0
        dut.wb_stb_i.value = 1
        dut.wb_we_i.value = 1
        dut.wb_adr_i.value = addr
        dut.wb_dat_i.value = original ^ 0xFFFFFFFF
        dut.wb_sel_i.value = 0xF
        for _ in range(3):
            await FallingEdge(dut.clk)
            ack, err = int(dut.wb_ack_o.value), int(dut.wb_err_o.value)
            assert (ack, err) == (0, 0), f"STB without CYC at {addr:#x}: ACK={ack} ERR={err}"
        dut.wb_stb_i.value = 0
        assert await bench.read(addr) == original, f"write without CYC at {addr:#x}"


async def load_tile(bench, rng, k, mult, shift, relu=0, lay=None):
    """Store one random A/B tile plus bias and configure it; return the inputs.

    Leaves the block configured and idle, so the caller issues its own CTRL
    write (``bench.start()`` or a raw value when other CTRL bits matter).
    Returns ``(a, b, bias, lay)`` with ``lay`` the bank plan used: the caller's
    (``lay``) or ``bench.layout(k)``.
    """
    n = bench.n
    a = [[rng.randint(-128, 127) for _ in range(k)] for _ in range(n)]
    b = [[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)]
    bias = [rng.randint(-1000, 1000) for _ in range(n)]
    lay = lay or bench.layout(k)
    await bench.store_bytes(lay["a_bank"], lay["a_off"], pack_a(a, n))
    await bench.store_bytes(lay["b_bank"], lay["b_off"], pack_b(b, n))
    await bench.set_bias(bias)
    await bench.configure(k, mult=mult, shift=shift, relu=relu, **lay)
    return a, b, bias, lay


async def check_tile(bench, lay, a, b, bias, mult, shift, relu, what):
    """Read the result tile back from its bank and compare it to the golden model."""
    n = bench.n
    raw = await bench.load_bytes(lay["out_bank"], lay["out_off"], n * n)
    got = [[nb.to_s8(raw[r * n + c]) for c in range(n)] for r in range(n)]
    _, want = gemm_int8(a, b, bias, mult, shift, relu)
    check(got, want, what)


@cocotb.test(skip=nb.array_n() != 4)
@cocotb.parametrize(shared=("A", "B"), side=("below", "above"))
async def test_shared_bank_boundary(dut, shared, side):
    """At N=4, moving an adjacent result one word into either operand is illegal."""
    bench = await setup(dut)
    n, k = bench.n, 3
    a_bank, b_bank = (1, 0) if shared == "A" else (0, 1)
    a_off, b_off = 0x44, 0x80  # A starts on an odd word
    operand_off = a_off if shared == "A" else b_off
    if side == "below":
        adjacent = operand_off - n * n
        overlap = adjacent + 4
    else:
        adjacent = operand_off + k * n
        overlap = adjacent - 4
    lay = dict(a_bank=a_bank, b_bank=b_bank, out_bank=1, a_off=a_off, b_off=b_off)

    # B copies the three distinct A columns into the result and sums them
    # in the fourth column. A shifted or swapped k-vector stays observable.
    a = [[r * k + i - 6 for i in range(k)] for r in range(n)]
    b = [[1, 0, 0, 1], [0, 1, 0, 1], [0, 0, 1, 1]]
    bias = [0] * n
    await bench.set_bias(bias)
    await bench.store_bytes(a_bank, a_off - 4, b"\xa5" * 4 + pack_a(a, n))
    await bench.store_bytes(b_bank, b_off, pack_b(b, n))
    await bench.store_bytes(lay["out_bank"], adjacent, b"\xa5" * (n * n))

    await bench.configure(k, mult=1, shift=0, relu=0, out_off=overlap, **lay)
    regions = [(a_bank, a_off, k * n), (b_bank, b_off, k * n),
               (lay["out_bank"], overlap, n * n)]
    before = [await bench.load_bytes(*region) for region in regions]
    await bench.start()
    st = await bench.wait_done()
    assert st & nb.ST_ERR and not st & nb.ST_DONE, f"overlap {side} {shared}: STATUS={st:#x}"
    assert (st >> 8) & 0xF == 3, f"overlap {side} {shared}: STATUS={st:#x}, want ERR_CODE=3"
    for region, original in zip(regions, before):
        assert await bench.load_bytes(*region) == original, f"rejected START changed {region}"

    lay["out_off"] = adjacent
    await bench.run_tile(k, mult=1, shift=0, relu=0, lay=lay)
    await check_tile(bench, lay, a, b, bias, 1, 0, 0, f"result {side} {shared}")


async def assert_busy(bench, what):
    """Guard a BUSY-only expectation: the denial rules only apply while BUSY."""
    st = await bench.read(nb.STATUS)
    assert st & nb.ST_BUSY, f"{what}: the tile already finished (STATUS={st:#x})"


@cocotb.test()
async def test_bus_error_denied_and_unmapped(dut):
    """Wishbone ERR on a denied bank access and on an unmapped address (spec 5.3, 6).

    While BUSY the active operand banks answer ERR. At ARRAY_N=8 that is the
    whole bank, because both macro ports serve the array; at ARRAY_N=4 it is
    only the active A, B and result ranges, because the array reads through the
    R port alone and the host fills the next tile through the RW port. Every
    denied write carries a sentinel, so the bit-exact result of the tile that
    was running proves the denial also kept the bank unwritten.
    """
    bench = await setup(dut)
    n = bench.n
    nbanks = 4 if n == 8 else 2
    rng = random.Random(SEED ^ 0xE44B)
    k, mult, shift = 256, 3, 9
    sentinel = 0x5A5A5A5A

    a, b, bias, lay = await load_tile(bench, rng, k, mult, shift)
    await bench.start()
    await ClockCycles(dut.clk, 4)  # BUSY is not visible in the first cycles
    await assert_busy(bench, "after START")

    # Unmapped: a bank index past the last bank is outside the address map.
    unmapped = nb.BANK_BASE * (nbanks + 1)
    assert await bench.write_err(unmapped, sentinel), \
        f"write to unmapped {unmapped:#06x} was not answered with ERR"
    assert await bench.read_err(unmapped), \
        f"read of unmapped {unmapped:#06x} was not answered with ERR"

    if n == 4:
        # An offset past the end of a bank is unmapped too. Only checkable at
        # the fallback: at ARRAY_N=8 a bank window is its full 4 KB, so the
        # next offset is already the next bank's window.
        past = bench.bank_addr(0, 2048)
        assert await bench.write_err(past, sentinel), \
            f"write past the end of bank 0 ({past:#06x}) was not ERR"
        assert await bench.read_err(past), \
            f"read past the end of bank 0 ({past:#06x}) was not ERR"

    if n == 8:
        # Both ports of an active operand bank serve the array: the whole bank
        # is denied, inside the operand range and outside it alike.
        for bank, role in ((lay["a_bank"], "A"), (lay["b_bank"], "B")):
            for off in (0, (k - 1) * n, 4092):
                await assert_busy(bench, f"before active {role} bank off {off:#x}")
                adr = bench.bank_addr(bank, off)
                assert await bench.write_err(adr, sentinel), \
                    f"write to the active {role} bank at {off:#x} was not ERR"
                assert await bench.read_err(adr), \
                    f"read of the active {role} bank at {off:#x} was not ERR"
        # "All other banks are host-accessible": that is the ping-pong. The
        # result bank is one of them; the host access waits for the RW port
        # when a result write wants it in the same cycle (spec 5.3).
        idle = next(bk for bk in range(nbanks)
                    if bk not in (lay["a_bank"], lay["b_bank"], lay["out_bank"]))
        for bank, off, what in ((idle, 0x40, "idle bank"),
                                (lay["out_bank"], 0x800, "result bank past the tile")):
            await assert_busy(bench, f"before {what}")
            adr = bench.bank_addr(bank, off)
            val = 0xC0FFEE00 | bank
            await bench.write(adr, val)          # raises BusError on ERR
            got = await bench.read(adr)
            assert got == val, f"{what}: wrote {val:#010x}, read {got:#010x}"
    else:
        # ARRAY_N = 4: range-based. Denied inside the active A, B and result
        # ranges; reachable everywhere else in the same banks.
        ranges = (
            (lay["a_bank"], lay["a_off"], lay["a_off"] + k * n, "A"),
            (lay["b_bank"], lay["b_off"], lay["b_off"] + k * n, "B"),
            (lay["out_bank"], lay["out_off"], lay["out_off"] + n * n, "result"),
        )
        for bank, lo, hi, role in ranges:
            for off, edge in ((lo, "first word"), (hi - 4, "last word")):
                await assert_busy(bench, f"before the {role} range {edge}")
                adr = bench.bank_addr(bank, off)
                assert await bench.write_err(adr, sentinel), \
                    f"write to the active {role} range {edge} ({off:#x}) was not ERR"
                assert await bench.read_err(adr), \
                    f"read of the active {role} range {edge} ({off:#x}) was not ERR"
        for bank, off, what in (
                (lay["out_bank"], lay["out_off"] + n * n, "just past the result range"),
                (lay["b_bank"], lay["b_off"] + k * n, "just past the B range"),
                (lay["a_bank"], 2044, "top of the A bank")):
            await assert_busy(bench, f"before {what}")
            adr = bench.bank_addr(bank, off)
            val = 0xC0FFEE00 | (off & 0xFF)
            await bench.write(adr, val)          # raises BusError on ERR
            got = await bench.read(adr)
            assert got == val, f"{what}: wrote {val:#010x}, read {got:#010x}"

    st = await bench.wait_done()
    assert st & nb.ST_DONE and not st & nb.ST_ERR, \
        f"tile run through the denied accesses: STATUS={st:#x}"
    await bench.write(nb.STATUS, nb.ST_DONE)
    await check_tile(bench, lay, a, b, bias, mult, shift, 0,
                     "tile run through denied bank accesses")


@cocotb.test()
async def test_soft_reset_mid_run(dut):
    """CTRL.SOFT_RESET while BUSY: idle and STATUS 0, no DONE for the aborted tile.

    The companion of ``test_reset_mid_run``, which uses the ``rst`` pin. The
    aborted tile must not raise DONE or ERR afterwards, and the block must go
    on to run a bit-exact tile.
    """
    bench = await setup(dut)
    rng = random.Random(SEED ^ 0x50F7)
    k, mult, shift = 128, 5, 8

    a, b, bias, _ = await load_tile(bench, rng, k, mult, shift)
    await bench.start()
    await ClockCycles(dut.clk, 20)
    assert await bench.read(nb.STATUS) & nb.ST_BUSY, "expected BUSY before SOFT_RESET"

    await bench.write(nb.CTRL, nb.CTRL_SOFT_RESET)
    st = await bench.read(nb.STATUS)
    assert st == 0, f"STATUS after SOFT_RESET {st:#x}, want 0"

    # The aborted tile must not report DONE later: wait out the rest of a run.
    await ClockCycles(dut.clk, 4 * k)
    st = await bench.read(nb.STATUS)
    assert st == 0, f"aborted tile reported STATUS={st:#x} after SOFT_RESET"

    await gemm_vs_golden(bench, a, b, bias, mult, shift, 0,
                         "tile after SOFT_RESET mid-run")


@cocotb.test()
async def test_irq_level_and_gate(dut):
    """One level irq, DONE or ERR, gated by CTRL.IRQ_EN (spec 6).

    IRQ_EN is a plain RW bit of CTRL, so every CTRL write carries it and a
    START that means to keep the gate open is written as START | IRQ_EN.
    ``irq`` is a gate over STATUS, not a latch: it follows DONE / ERR while
    IRQ_EN is set and drops when either the status bit or the gate goes away.
    """
    bench = await setup(dut)
    rng = random.Random(SEED ^ 0x1E90)
    k, mult, shift = 64, 3, 9

    async def irq():
        await FallingEdge(dut.clk)   # outputs settled, as in Bench._xfer
        return int(dut.irq.value)

    assert await irq() == 0, "irq high out of reset"

    # Gate closed: a plain START writes IRQ_EN as 0, so DONE must not raise irq.
    a, b, bias, lay = await load_tile(bench, rng, k, mult, shift)
    await bench.start()
    st = await bench.wait_done()
    assert st & nb.ST_DONE and not st & nb.ST_ERR, f"first tile: STATUS={st:#x}"
    assert await irq() == 0, "irq high on DONE with IRQ_EN clear"
    await bench.write(nb.STATUS, nb.ST_DONE)

    # Gate open: low while BUSY, high on DONE, low again after the RW1C clear.
    await bench.configure(k, mult=mult, shift=shift, relu=0, **lay)
    await bench.write(nb.CTRL, nb.CTRL_START | nb.CTRL_IRQ_EN)
    await ClockCycles(dut.clk, 4)
    assert await bench.read(nb.STATUS) & nb.ST_BUSY, "expected BUSY after START"
    assert await irq() == 0, "irq high while BUSY with neither DONE nor ERR"
    st = await bench.wait_done()
    assert st & nb.ST_DONE and not st & nb.ST_ERR, f"gated tile: STATUS={st:#x}"
    assert await irq() == 1, "irq low on DONE with IRQ_EN set"
    await bench.write(nb.STATUS, nb.ST_DONE)
    assert await irq() == 0, "irq still high after DONE was cleared (RW1C)"

    # A rejected START raises irq through ERR (ERR_CODE 5, START while BUSY).
    await bench.configure(k, mult=mult, shift=shift, relu=0, **lay)
    await bench.write(nb.CTRL, nb.CTRL_START | nb.CTRL_IRQ_EN)
    await ClockCycles(dut.clk, 4)
    assert await bench.read(nb.STATUS) & nb.ST_BUSY, "expected BUSY after START"
    await bench.write(nb.CTRL, nb.CTRL_START | nb.CTRL_IRQ_EN)   # rejected
    st = await bench.read(nb.STATUS)
    assert st & nb.ST_ERR and (st >> 8) & 0xF == 5, \
        f"START while BUSY: STATUS={st:#x}"
    assert await irq() == 1, "irq low on a rejected START with IRQ_EN set"
    await bench.write(nb.STATUS, nb.ST_ERR)
    st = await bench.read(nb.STATUS)
    assert st & nb.ST_BUSY and not st & (nb.ST_DONE | nb.ST_ERR), \
        f"expected a clean BUSY after the RW1C clear: STATUS={st:#x}"
    assert await irq() == 0, "irq still high after ERR was cleared (RW1C)"

    # DONE pending: irq follows IRQ_EN alone, and STATUS is untouched by it.
    st = await bench.wait_done()
    assert st & nb.ST_DONE, f"tile after the rejected START: STATUS={st:#x}"
    assert await irq() == 1, "irq low on DONE with IRQ_EN set"
    await bench.write(nb.CTRL, 0)                       # IRQ_EN cleared
    assert await irq() == 0, "irq high with IRQ_EN cleared and DONE pending"
    st = await bench.read(nb.STATUS)
    assert st & nb.ST_DONE, f"closing the gate changed STATUS: {st:#x}"
    await bench.write(nb.CTRL, nb.CTRL_IRQ_EN)          # IRQ_EN set again
    assert await irq() == 1, "irq low with IRQ_EN set again and DONE pending"
    await bench.write(nb.STATUS, nb.ST_DONE)
    assert await irq() == 0, "irq still high after DONE was cleared"

    await check_tile(bench, lay, a, b, bias, mult, shift, 0,
                     "tile run through the irq checks")


# ---------------------------------------------------------- status event precedence
# Issue #265. done_set is a one-cycle pulse, and the host register file samples
# it at the rising edge that ends the cycle it is high in. A bus write accepted
# at that same edge takes effect together with it, and the precedence is
#
#   SOFT_RESET, or the clear that comes with a valid START   over   DONE arriving
#   DONE arriving                                            over   a STATUS RW1C write
#
# so a reset or a new operation never shows the previous tile's completion, and
# a RW1C write only ever clears what STATUS already held: the completion that
# arrives with it is kept, because the host cannot have seen it yet.
#
# start and soft_reset are registered in npu_host, so a CTRL write accepted in
# the last TAIL cycle puts its pulse in the cycle done_set is sampled -- where
# the controller is already idle, so that START is valid. Each test parks on
# falling edges, where every signal holds the value the next rising edge will
# sample, until the cycle it needs is running, issues the write through
# Bench.write_now so that edge accepts it, and asserts the two events coincided
# before judging STATUS. RTL-only: a netlist has no done_set or u_ctrl to
# observe (see GATE_LEVEL above).

# K = 1, both operands at offset 0, result at offset 64 of bank 0: legal at
# ARRAY_N = 4 (two banks) and at 8, and the shortest tile there is.
STATUS_LAY = dict(a_bank=0, b_bank=1, out_bank=0, a_off=0, b_off=0, out_off=64)


def bit(sig):
    return int(sig.value)


async def park_until(dut, cond, what, limit=20000):
    """Park on falling edges until ``cond()`` holds; return at that edge.

    What ``cond`` reads there is what the next rising edge samples, so a
    ``Bench.write_now`` issued right after the return is accepted by exactly
    that edge.
    """
    for _ in range(limit):
        await FallingEdge(dut.clk)
        if cond():
            return
    raise TimeoutError(f"{what}: never observed")


async def irq_level(dut):
    """``irq`` with the outputs settled, as ``Bench._xfer`` reads ACK."""
    await FallingEdge(dut.clk)
    return bit(dut.irq)


def last_tail_cycle(dut):
    """The cycle whose rising edge returns the FSM to idle and raises done_set."""
    ctrl = dut.u_ctrl
    return (bit(ctrl.state) == int(ctrl.S_TAIL.value)
            and int(ctrl.cnt.value) == int(ctrl.REQ_LAT.value) - 1)


async def start_short_tile(bench):
    """START the configured K = 1 tile with the irq gate open."""
    await bench.write(nb.CTRL, nb.CTRL_START | nb.CTRL_IRQ_EN)


async def write_on_done_set(bench, adr, dat, what):
    """Write ``adr`` in the done_set cycle, through the bus, as a host would.

    Returns once the write is ACKed, after asserting -- from the cycle the
    write is on the bus in, before the edge that takes it -- that the write
    was a register write there and that done_set was high.
    """
    dut = bench.dut
    await park_until(dut, lambda: bit(dut.done_set), f"{what}: done_set")
    wr = cocotb.start_soon(bench.write_now(adr, dat))
    await Timer(1, unit="ns")
    assert bit(dut.u_host.reg_wr) == 1, f"{what}: the write is not on the bus in the done_set cycle"
    assert bit(dut.done_set) == 1, f"{what}: done_set is not high in the cycle the write lands in"
    await wr


async def write_ctrl_on_last_tail(bench, dat, pulse, what):
    """Write CTRL in the last TAIL cycle; assert its pulse meets done_set.

    ``pulse`` is the top-level net the write raises (``dut.soft_reset`` or
    ``dut.start``). Returns at the falling edge of the done_set cycle, with
    that edge's rising edge still ahead, after asserting both are high.
    """
    dut = bench.dut
    await park_until(dut, lambda: last_tail_cycle(dut), f"{what}: the last TAIL cycle")
    await bench.write_now(nb.CTRL, dat)
    assert bit(pulse) == 1, f"{what}: the CTRL write did not take effect in the done_set cycle"
    assert bit(dut.done_set) == 1, f"{what}: done_set is not high with the CTRL pulse"


@cocotb.test(skip=GATE_LEVEL)
async def test_done_set_beats_status_w1c(dut):
    """A STATUS.DONE clear accepted as DONE arrives keeps DONE (issue #265).

    RW1C clears what STATUS held before the write; the completion arriving
    with it is kept. Losing it hangs a polling driver. Handler variant:
    ERR_CODE 5 pending from a rejected START, and STATUS = 0x6 on the
    completion edge keeps DONE while clearing ERR and ERR_CODE. An ordinary
    clear, not coincident with anything, still clears and drops irq.
    """
    bench = await setup(dut)
    rng = random.Random(SEED ^ 0x2650)
    a, b, bias, lay = await load_tile(bench, rng, 1, 3, 9, lay=STATUS_LAY)

    await start_short_tile(bench)
    await write_on_done_set(bench, nb.STATUS, nb.ST_DONE, "a DONE clear against done_set")
    st = await bench.read(nb.STATUS)
    assert st == nb.ST_DONE, (
        f"STATUS={st:#x} after a DONE clear on the done_set edge, want 0x2: "
        f"the completion was lost")
    assert await irq_level(dut) == 1, "irq low on a DONE kept through the RW1C write"
    await bench.write(nb.STATUS, nb.ST_DONE)
    assert await bench.read(nb.STATUS) == 0, "an ordinary DONE clear did not clear"
    assert await irq_level(dut) == 0, "irq high after an ordinary DONE clear"

    # The handler case: a START while BUSY is rejected and raises ERR_CODE 5;
    # the handler clears DONE and ERR in one write as the running tile ends.
    await start_short_tile(bench)
    await ClockCycles(dut.clk, 4)
    st = await bench.read(nb.STATUS)
    assert st == nb.ST_BUSY, f"STATUS={st:#x} while the K = 1 tile runs, want BUSY alone"
    await bench.write(nb.CTRL, nb.CTRL_START | nb.CTRL_IRQ_EN)            # rejected
    st = await bench.read(nb.STATUS)
    assert st == nb.ST_BUSY | nb.ST_ERR | (5 << 8), \
        f"START while BUSY: STATUS={st:#x}, want BUSY | ERR | ERR_CODE 5"
    await write_on_done_set(bench, nb.STATUS, nb.ST_DONE | nb.ST_ERR,
                            "STATUS = 0x6 against done_set")
    st = await bench.read(nb.STATUS)
    assert st == nb.ST_DONE, (
        f"STATUS={st:#x} after STATUS = 0x6 on the done_set edge, want 0x2: "
        f"DONE kept, ERR and ERR_CODE cleared")
    assert await irq_level(dut) == 1, "irq low on the kept DONE"
    await bench.write(nb.STATUS, nb.ST_DONE)
    assert await bench.read(nb.STATUS) == 0, "a later ordinary DONE clear did not clear"
    assert await irq_level(dut) == 0, "irq high after the later DONE clear"
    await check_tile(bench, lay, a, b, bias, 3, 9, 0,
                     "tile run through a rejected START and a coincident STATUS write")


@cocotb.test(skip=GATE_LEVEL)
async def test_soft_reset_beats_done_set(dut):
    """SOFT_RESET taking effect as DONE arrives leaves STATUS 0 (issue #265).

    Reset wins over the completion: no DONE, irq low though the same CTRL
    write set IRQ_EN, PERF_CYCLES 0, and nothing arrives later for the
    aborted tile. CTRL reads IRQ_EN still set, and the next tile raises irq.
    """
    bench = await setup(dut)
    rng = random.Random(SEED ^ 0x2651)
    a, b, bias, lay = await load_tile(bench, rng, 1, 3, 9, lay=STATUS_LAY)

    await start_short_tile(bench)
    await write_ctrl_on_last_tail(bench, nb.CTRL_SOFT_RESET | nb.CTRL_IRQ_EN,
                                  dut.soft_reset, "SOFT_RESET against done_set")
    st = await bench.read(nb.STATUS)
    assert st == 0, (
        f"STATUS={st:#x} after SOFT_RESET on the done_set edge, want 0: "
        f"the aborted tile's DONE survived the reset")
    assert await irq_level(dut) == 0, "irq high after SOFT_RESET with IRQ_EN set"
    assert await bench.read(nb.PERF_CYCLES) == 0, "PERF_CYCLES not cleared by SOFT_RESET"
    # Read IRQ_EN here: the next START writes it again and would hide a loss.
    ctrl = await bench.read(nb.CTRL)
    assert ctrl & nb.CTRL_IRQ_EN, f"CTRL={ctrl:#x}: SOFT_RESET did not keep IRQ_EN set"

    # No delayed DONE: outlast a whole K = 1 tile, then some.
    await ClockCycles(dut.clk, 6 * bench.n + 32)
    assert await bench.read(nb.STATUS) == 0, "the aborted tile reported STATUS after SOFT_RESET"
    assert await irq_level(dut) == 0, "irq high after SOFT_RESET with STATUS 0"

    await start_short_tile(bench)
    st = await bench.wait_done()
    assert st == nb.ST_DONE, f"tile after SOFT_RESET: STATUS={st:#x}"
    assert await irq_level(dut) == 1, "irq low on DONE after SOFT_RESET"
    await bench.write(nb.STATUS, nb.ST_DONE)
    assert await irq_level(dut) == 0, "irq high after DONE was cleared"
    await check_tile(bench, lay, a, b, bias, 3, 9, 0,
                     "tile after SOFT_RESET on the done_set edge")


@cocotb.test(skip=GATE_LEVEL)
async def test_start_beats_done_set(dut):
    """A valid START accepted as DONE arrives clears that DONE (issue #265).

    This is the back-to-back rule, a new operation clears the previous DONE
    and ERR, hit one cycle earlier than a polling driver can: the completion
    must not stand into the new tile as STATUS 0x003 with irq high. The new
    tile runs its full length and completes normally.
    """
    bench = await setup(dut)
    rng = random.Random(SEED ^ 0x2652)
    # Measure an uninterrupted tile with its operands in different banks and
    # offsets from the collision case. Equal-size tiles take the same cycles.
    ref_lay = dict(a_bank=1, b_bank=0, out_bank=0, a_off=16, b_off=32, out_off=128)
    # A missed operand write must produce a reproducible mismatch even if
    # earlier tests left data in SRAM.
    await bench.store_bytes(ref_lay["a_bank"], ref_lay["a_off"], bytes(bench.n))
    await bench.store_bytes(ref_lay["b_bank"], ref_lay["b_off"], bytes(bench.n))
    a, b, bias, _ = await load_tile(bench, random.Random(265), 1, 3, 9, lay=ref_lay)
    await bench.start()
    assert await bench.wait_done() == nb.ST_DONE
    ref = await bench.read(nb.PERF_CYCLES)
    await check_tile(bench, ref_lay, a, b, bias, 3, 9, 0, "uninterrupted reference tile")
    await bench.write(nb.STATUS, nb.ST_DONE)

    a, b, bias, lay = await load_tile(bench, rng, 1, 3, 9, lay=STATUS_LAY)
    await start_short_tile(bench)
    await write_ctrl_on_last_tail(bench, nb.CTRL_START | nb.CTRL_IRQ_EN,
                                  dut.start, "START against done_set")
    st = await bench.read(nb.STATUS)
    assert st == nb.ST_BUSY, (
        f"STATUS={st:#x} with START on the done_set edge, want 0x1: "
        f"the previous tile's DONE outlived its tile")
    assert await irq_level(dut) == 0, "irq high while the new tile is BUSY and nothing else"

    st = await bench.wait_done()
    assert st == nb.ST_DONE, f"the new tile: STATUS={st:#x}, want DONE alone"
    assert await irq_level(dut) == 1, "irq low on the new tile's DONE"
    assert await bench.read(nb.PERF_CYCLES) == ref, "the new tile did not run its full length"
    await bench.write(nb.STATUS, nb.ST_DONE)
    assert await irq_level(dut) == 0, "irq high after DONE was cleared"
    await check_tile(bench, lay, a, b, bias, 3, 9, 0, "tile STARTed on the done_set edge")


# ------------------------------------------------------- host / compute overlap
# Spec sections 2 and 5: the host fills tile t+1 while the array computes tile t.

PP_TILES = 4
# Decision 0003: at ARRAY_N=4 one bank holds the current A tile, the next one and
# the result, so overlap holds only for K <= 254 (two 1016-byte slots + 16 B).
PP_FALLBACK_K = 254


def pingpong_plan(n, t):
    """Bank plan of tile ``t`` (spec 5.1 / 5.2).

    N=8: A alternates between banks 0/1, B between 2/3, and the result goes to
    the idle A bank above the next A tile. N=4: no spare bank, so the operands
    alternate between two offsets and the result sits beside them in bank 0.
    """
    if n == 8:
        s = t % 2
        return dict(a_bank=s, b_bank=2 + s, out_bank=1 - s,
                    a_off=0, b_off=0, out_off=2048)
    slot = (t % 2) * PP_FALLBACK_K * n
    return dict(a_bank=0, b_bank=1, out_bank=0, a_off=slot, b_off=slot,
                out_off=2 * PP_FALLBACK_K * n)


async def run_pingpong(bench, tiles, overlap, rng=None):
    """Run ``tiles`` in order, loading tile t+1 during (or after) tile t.

    With ``rng`` the fill order, start delay and write spacing are random and
    every tile also takes a denied write into each active operand; without it
    writes are back to back, which is what the cycle counts are taken from.

    BUSY is judged from the ``irq`` port alone (so this holds on a netlist too):
    with IRQ_EN set and DONE cleared before START, ``irq`` still low at the
    falling edge that shows ACK means the write was accepted before the tile
    finished.

    Returns ``(outputs, cycles, perf_cycles, busy_acks)``. ``cycles`` runs from
    the first operand write to the last DONE, result read-back excluded.
    """
    dut, n = bench.dut, bench.n
    busy_acks = [{"A": 0, "B": 0} for _ in tiles]

    async def fill(t, running):
        lay = pingpong_plan(n, t)
        tile = tiles[t]
        words = [
            (role, bench.bank_addr(bank, off + i),
             int.from_bytes(data[i:i + 4], "little"))
            for role, bank, off, data in (
                ("A", lay["a_bank"], lay["a_off"], pack_a(tile["a"], n)),
                ("B", lay["b_bank"], lay["b_off"], pack_b(tile["b"], n)))
            for i in range(0, len(data), 4)
        ]
        # Interleave A and B (equal in size), so both are written while BUSY:
        # a whole A tile alone already takes longer than one compute.
        if rng:
            rng.shuffle(words)
        else:
            half = len(words) // 2
            words = [w for pair in zip(words[:half], words[half:]) for w in pair]
        for role, adr, word in words:
            gap = rng.choice((0, 0, 0, 1, 2, 7)) if rng else 0
            if gap:
                await ClockCycles(dut.clk, gap)
            await bench.write(adr, word)  # raises BusError on ERR
            if running and not int(dut.irq.value):
                busy_acks[t][role] += 1

    outputs, perf, readback_ns = [], 0, 0
    begin = get_sim_time(unit="ns")
    await fill(0, False)
    for t, tile in enumerate(tiles):
        lay, k = pingpong_plan(n, t), tile["k"]
        # Only now: BIAS writes are dropped while the previous tile is BUSY.
        await bench.set_bias(tile["bias"])
        await bench.configure(k, mult=tile["mult"], shift=tile["shift"],
                              relu=tile["relu"], **lay)
        await bench.write(nb.CTRL, nb.CTRL_START | nb.CTRL_IRQ_EN)
        if rng:
            # Negative control: the last k-vector of each active operand, which
            # the array has not read yet, so a leaked write would show.
            for bank, off in ((lay["a_bank"], lay["a_off"]),
                              (lay["b_bank"], lay["b_off"])):
                adr = bench.bank_addr(bank, off + (k - 1) * n)
                assert await bench.write_err(adr, 0x5A5A5A5A), \
                    f"tile {t}: write into active operand {adr:#06x} was not ERR"
                assert not int(dut.irq.value), f"tile {t}: finished too early"
        if overlap and t + 1 < len(tiles):
            if rng:
                await ClockCycles(dut.clk, rng.randint(1, 128))
            await fill(t + 1, True)
        for _ in range(2000):
            if int(dut.irq.value):
                break
            await FallingEdge(dut.clk)

        mark = get_sim_time(unit="ns")
        end = mark
        st = await bench.read(nb.STATUS)
        assert st & nb.ST_DONE and not st & nb.ST_ERR, f"tile {t}: STATUS={st:#x}"
        perf += await bench.read(nb.PERF_CYCLES)
        raw = await bench.load_bytes(lay["out_bank"], lay["out_off"], n * n)
        outputs.append(
            [[nb.to_s8(raw[r * n + c]) for c in range(n)] for r in range(n)])
        await bench.write(nb.STATUS, nb.ST_DONE)
        if t + 1 < len(tiles):
            readback_ns += get_sim_time(unit="ns") - mark
            if not overlap:
                await fill(t + 1, False)
    cycles = round((end - begin - readback_ns) / 10)  # 10 ns: nb clock period
    return outputs, cycles, perf, busy_acks


@cocotb.test()
async def test_overlapped_fill(dut):
    """Load tile t+1 while tile t computes, over several ping-pong swaps.

    Three passes over the same tiles, each compared byte for byte: a randomized
    overlapped one, then back-to-back overlapped and serialized ones that give
    ``U_e2e`` (spec section 8).
    """
    bench = await setup(dut)
    n = bench.n
    k_cap = 256 if n == 8 else PP_FALLBACK_K
    rng = random.Random(SEED ^ 0x0F111)
    tiles = []
    for t in range(PP_TILES):
        k = k_cap if t == 0 else rng.randint(192, k_cap)
        tiles.append(dict(
            k=k,
            a=[[rng.randint(-128, 127) for _ in range(k)] for _ in range(n)],
            b=[[rng.randint(-128, 127) for _ in range(n)] for _ in range(k)],
            bias=[rng.randint(-5000, 5000) for _ in range(n)],
            mult=rng.randint(1, 7), shift=rng.randint(8, 11), relu=rng.randint(0, 1)))
    want = [gemm_int8(x["a"], x["b"], x["bias"], x["mult"], x["shift"], x["relu"])[1]
            for x in tiles]

    async def run(what, overlap, pass_rng=None):
        outputs, cycles, perf, acks = await run_pingpong(bench, tiles, overlap, pass_rng)
        for t, (got, exp) in enumerate(zip(outputs, want)):
            check(got, exp, f"{what} tile {t} seed={SEED}")
        if overlap:
            for t in range(1, PP_TILES):
                assert sum(acks[t].values()) > 0, \
                    f"{what}: no write of tile {t} was ACKed while BUSY"
            for role in "AB":
                assert sum(x[role] for x in acks) > 0, \
                    f"{what}: no next-tile {role} write was ACKed while BUSY"
        return cycles, perf, sum(sum(x.values()) for x in acks)

    _, _, random_acks = await run("random overlapped", True, rng)
    over_cycles, over_perf, over_acks = await run("overlapped", True)
    ser_cycles, ser_perf, _ = await run("serialized", False)

    # Overlap moves host loads under the compute; it does not change the compute.
    assert over_perf == ser_perf, f"PERF_CYCLES {over_perf} != {ser_perf}"
    assert over_cycles < ser_cycles, \
        f"overlap saved nothing: {over_cycles} >= {ser_cycles} cycles"
    macs = sum(n * x["k"] * n for x in tiles)
    nb.record_result("overlapped_fill", {
        "array_n": n, "tiles": PP_TILES, "K": [x["k"] for x in tiles],
        "busy_write_acks_random": random_acks,
        "busy_write_acks_back_to_back": over_acks,
        "cycles_overlapped": over_cycles, "cycles_serialized": ser_cycles,
        "u_e2e_overlapped": macs / (over_cycles * n * n),
        "u_e2e_serialized": macs / (ser_cycles * n * n),
        "u_array": macs / (over_perf * n * n),
        "seed": SEED, "mismatches": 0, "basis": "simulated",
    })


# ------------------------------------------------- drain-FSM / requantizer seam
# npu_requant's pipeline depth is spelled once, structurally (the v1 / v2 /
# out_vld flops), and npu_ctrl's S_TAIL counts REQ_LAT cycles so the drain has
# emptied before DONE. Nothing in the RTL ties those two together, so the test
# below does (issue #149).


# RTL-only: the netlist has no u_ctrl.REQ_LAT to read (see GATE_LEVEL above).
@cocotb.test(skip=GATE_LEVEL)
async def test_requant_latency_matches_req_lat(dut):
    """npu_ctrl's REQ_LAT equals npu_requant's measured in_vld -> out_vld delay.

    Watches the requantizer's own valid pair through a real tile -- ``drain_vld``
    (its ``in_vld``) and ``rq_vld`` (its ``out_vld``) -- measures the delay
    between them, and compares it with the ``REQ_LAT`` the FSM actually used.
    Then checks the consequence that makes the match matter: ``done_set`` must
    rise strictly after the last result word, or the host can observe DONE
    before the final ``out_word`` reaches its bank.

    A requantizer that gains or loses a register stage fails the first
    assertion, and so does a REQ_LAT shortened below the real latency: either
    perturbation breaks ``measured == req_lat``. The ``done_set`` check is the
    second, kept because it is the consequence that makes the match matter.
    """
    bench = await setup(dut)
    n = bench.n
    nwords = n * n // 4
    req_lat = int(dut.u_ctrl.REQ_LAT.value)
    assert req_lat > 0, f"REQ_LAT={req_lat}: S_TAIL would not drain at all"

    rng = random.Random(SEED ^ 0x1A7)
    k, mult, shift = 16, 3, 9
    a, b, bias, lay = await load_tile(bench, rng, k, mult, shift)
    await bench.start()

    # One sample per cycle, no bus traffic in flight: drain_vld and rq_vld are
    # read at the settling point Bench._xfer uses, so each sample is the value
    # that cycle presented to npu_banks.
    drain, rq, done = [], [], None
    for cyc in range(k + 2 * n + nwords + 4 * req_lat + 64):
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
        if int(dut.drain_vld.value):
            drain.append(cyc)
        if int(dut.rq_vld.value):
            rq.append(cyc)
        if done is None and int(dut.done_set.value):
            done = cyc
        elif done is not None:
            break                      # one cycle past done_set: rq_vld is done

    assert done is not None, "done_set never rose; the tile did not finish"
    assert len(drain) == nwords, \
        f"drain_vld high for {len(drain)} cycles, want {nwords} result words"
    assert len(rq) == nwords, \
        f"rq_vld high for {len(rq)} cycles, want {nwords} result words"
    assert drain == list(range(drain[0], drain[0] + nwords)), \
        f"drain_vld is not one contiguous run: {drain}"
    assert rq == list(range(rq[0], rq[0] + nwords)), \
        f"rq_vld is not one contiguous run: {rq}"

    measured = rq[0] - drain[0]
    assert measured == req_lat, (
        f"npu_requant delays in_vld by {measured} cycles, but npu_ctrl's S_TAIL "
        f"counts REQ_LAT={req_lat}: the drain FSM and the requantizer disagree "
        f"about the pipeline depth")
    assert rq[-1] - drain[-1] == measured, (
        f"the requantizer's latency changed within one tile: first word "
        f"{measured}, last word {rq[-1] - drain[-1]}")
    assert done > rq[-1], (
        f"done_set rose at cycle {done} but the last result word was written at "
        f"cycle {rq[-1]}: the host can observe DONE before the final out_word "
        f"reaches its bank")

    nb.record_result("requant_latency", {
        "array_n": n, "measured_cycles": measured, "req_lat": req_lat,
        "result_words": len(rq), "basis": "simulated",
    })

    st = await bench.read(nb.STATUS)
    assert st & nb.ST_DONE and not st & nb.ST_ERR, f"STATUS={st:#x}"
    await bench.write(nb.STATUS, nb.ST_DONE)
    await check_tile(bench, lay, a, b, bias, mult, shift, 0,
                     "tile measured for requantizer latency")


# ------------------------------------------------------------- partial SEL
# Spec section 6: SEL[3:0] is honored. All 16 values are driven, so every lane
# is seen both enabled and disabled, alone and in combination (issue #266).


def sel_merge(old, new, sel):
    """``old`` with the bytes of ``new`` enabled by ``sel``; exact, per lane."""
    mask = sum(0xFF << (8 * lane) for lane in range(4) if (sel >> lane) & 1)
    return (old & ~mask | new & mask) & 0xFFFFFFFF


# (initial word, written word): every bit is seen to go 0 -> 1 and 1 -> 0, and
# the mixed pair differs in every byte.
SEL_PATTERNS = (
    (0x00000000, 0xFFFFFFFF),
    (0xFFFFFFFF, 0x00000000),
    (0x12345678, 0xEDCBA987),
)


@cocotb.test()
async def test_partial_sel_bank_window(dut):
    """A bank-window write changes exactly the enabled bytes; SEL=0 none."""
    bench = await setup(dut)
    nbanks = 4 if bench.n == 8 else 2
    for bank in range(nbanks):
        adr = bench.bank_addr(bank, 0x40)
        for old, new in SEL_PATTERNS:
            for sel in range(16):
                await bench.write(adr, old)
                await bench.write(adr, new, sel=sel)
                got = await bench.read(adr)
                want = sel_merge(old, new, sel)
                assert got == want, (
                    f"bank {bank} SEL={sel:#06b} {old:#010x} <- {new:#010x}: "
                    f"read {got:#010x}, want {want:#010x}")


@cocotb.test()
async def test_partial_sel_registers(dut):
    """Every writable register field keeps its disabled lanes (spec 6).

    ``implemented`` is the set of bits the register holds; all others must
    read 0 whatever was written.
    """
    bench = await setup(dut)
    regs = [
        ("K", nb.K, 0x000001FF),
        ("BANKS", nb.BANKS, 0x00FFFFFF),
        ("A_OFF", nb.A_OFF, 0xFFFFFFFF),
        ("B_OFF", nb.B_OFF, 0xFFFFFFFF),
        ("OUT_OFF", nb.OUT_OFF, 0xFFFFFFFF),
        ("REQ_MULT", nb.REQ_MULT, 0x0000FFFF),
        ("REQ_CTRL", nb.REQ_CTRL, 0x0000013F),
    ] + [(f"BIAS[{j}]", nb.BIAS_BASE + 4 * j, 0xFFFFFFFF) for j in range(bench.n)]
    for name, adr, implemented in regs:
        for old, new in SEL_PATTERNS:
            for sel in range(16):
                await bench.write(adr, old)
                await bench.write(adr, new, sel=sel)
                got = await bench.read(adr)
                want = sel_merge(old, new, sel) & implemented
                assert got == want, (
                    f"{name} SEL={sel:#06b} {old:#010x} <- {new:#010x}: "
                    f"read {got:#010x}, want {want:#010x}")


@cocotb.test()
async def test_partial_sel_ctrl_status(dut):
    """CTRL and STATUS accept lane 0 alone and ignore writes without it."""
    bench = await setup(dut)
    rng = random.Random(SEED ^ 0x5E1)
    lane0_off = range(0, 16, 2)  # every SEL value with SEL[0]=0

    # Set and then clear IRQ_EN with lane 0 alone. A write without lane 0
    # must leave the last value in place.
    for irq_en in (nb.CTRL_IRQ_EN, 0):
        await bench.write(nb.CTRL, irq_en, sel=0x1)
        got = await bench.read(nb.CTRL)
        assert got == irq_en, f"CTRL SEL=0b0001: read {got:#x}, want {irq_en:#x}"
        for sel in lane0_off:
            await bench.write(nb.CTRL, irq_en ^ nb.CTRL_IRQ_EN, sel=sel)
            got = await bench.read(nb.CTRL)
            assert got == irq_en, f"CTRL SEL={sel:#06b}: read {got:#x}, want {irq_en:#x}"

    # A second START while BUSY leaves DONE, ERR and ERR_CODE=5 all set, so
    # every clearable STATUS field has something to lose.
    await load_tile(bench, rng, 64, 5, 8)
    await bench.start()
    await bench.start()
    await bench.wait_done(mask=nb.ST_DONE)
    want = nb.ST_DONE | nb.ST_ERR | (5 << 8)
    st = await bench.read(nb.STATUS)
    assert st == want, f"setup: STATUS={st:#x}, want {want:#x}"

    for sel in lane0_off:
        for adr, dat, what in (
                (nb.STATUS, 0xFFFFFFFF, "STATUS clear"),
                (nb.CTRL, nb.CTRL_START, "START"),
                (nb.CTRL, nb.CTRL_SOFT_RESET, "SOFT_RESET")):
            await bench.write(adr, dat, sel=sel)
            await ClockCycles(dut.clk, 3)  # a START/SOFT_RESET would show by now
            st = await bench.read(nb.STATUS)
            assert st == want, f"{what} SEL={sel:#06b}: STATUS={st:#x}, want {want:#x}"

    # The same clear with SEL[0]=1 alone does take effect.
    await bench.write(nb.STATUS, nb.ST_DONE | nb.ST_ERR, sel=0x1)
    st = await bench.read(nb.STATUS)
    assert st == 0, f"STATUS clear SEL=0b0001: STATUS={st:#x}"
