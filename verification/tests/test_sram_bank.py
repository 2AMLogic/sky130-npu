"""``npu_sram_bank`` read-data hold: each port keeps its last read until it
reads again (the timing contract at the top of the module).

The bit-exact suite only sees the read data the NPU consumes, so it cannot
catch a bank that corrupts an output between reads. This module drives the bank
directly and compares each port's whole output on every cycle: both ports at the
consuming rising edge, and a port that accepted no new read also in the low
phase before that edge and in the high phase after it. Comparisons are
on the bit string, so an unknown (``x``/``z``) bit is a mismatch. No same-word
read/write is ever issued in one cycle (the contract leaves it undefined).

  python verification/runner.py --toplevel npu_sram_bank \\
      --sources rtl/pdk/sky130/npu_sram_bank.v \\
      --param DEPTH_WORDS=1024 --test-module test_sram_bank
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

# Distinct words at distinct addresses; bit 0 differs between old and new data.
ADDR_A, ADDR_B, ADDR_C = 3, 0x155, 0x2AA
WORD_A, WORD_B, WORD_C = 0xA5C30F96, 0x3C5AF069, 0x0FF055AA
NEW_A = 0x5A3CF069


class Bank:
    """Inputs change on the falling edge, so each call is one rising edge.

    ``held`` is what each port must show: its last enabled read, or nothing
    (unchecked) before the first one.
    """

    def __init__(self, dut):
        self.dut = dut
        self.width = len(dut.rw_rdata)
        self.mem = {}
        self.held = {}
        self.fresh = set()  # ports that accepted a read at the last edge

    def check(self, port, what):
        if port not in self.held:
            return
        got = str(getattr(self.dut, f"{port}_rdata").value)
        want = format(self.held[port], f"0{self.width}b")
        assert got == want, f"{port} {what} mismatch: got {got}, want {want}"

    def check_held(self, when):
        for port in ("rw", "r"):
            if port not in self.fresh:
                self.check(port, f"hold {when}")

    async def cycle(self, rw_en=0, rw_we=0, rw_addr=0, rw_wdata=0,
                    r_en=0, r_addr=0):
        dut = self.dut
        dut.rw_en.value = rw_en
        dut.rw_we.value = rw_we
        dut.rw_addr.value = rw_addr
        dut.rw_wdata.value = rw_wdata
        dut.r_en.value = r_en
        dut.r_addr.value = r_addr

        # Clock low. A fresh read may still be on its way here (the macro
        # drives it some time after the falling edge), so skip those ports.
        await Timer(2, "ns")
        self.check_held("in the low phase")

        # Sample as the consumer does (decision 0005), at the rising edge
        # before sequential updates.
        await RisingEdge(dut.clk)
        for port in ("rw", "r"):
            self.check(port, "at the clock edge")

        if rw_en and rw_we == 0:
            self.held["rw"] = self.mem[rw_addr]
        if r_en:
            self.held["r"] = self.mem[r_addr]
        self.fresh = set()
        if rw_en and rw_we == 0:
            self.fresh.add("rw")
        if r_en:
            self.fresh.add("r")
        if rw_en and rw_we:
            assert rw_we == 0xF, "the model here tracks full-word writes only"
            self.mem[rw_addr] = rw_wdata

        # Clock high, updates settled: a port that accepted no read at this
        # edge (idle, or an RW write) still shows its held word.
        await Timer(4, "ns")
        self.check_held("after the clock edge")

        await FallingEdge(dut.clk)


@cocotb.test()
async def test_read_data_held_until_next_read(dut):
    # The 1024-word bank serves the 8 x 8 array at its 50 MHz target
    # (spec section 1). A falling-edge read has 10 ns to reach the consumer.
    cocotb.start_soon(Clock(dut.clk, 20, "ns").start())
    await FallingEdge(dut.clk)
    bank = Bank(dut)

    for addr, word in ((ADDR_A, WORD_A), (ADDR_B, WORD_B), (ADDR_C, WORD_C)):
        await bank.cycle(rw_en=1, rw_we=0xF, rw_addr=addr, rw_wdata=word)

    # Both ports read the same word.
    await bank.cycle(rw_en=1, rw_addr=ADDR_A, r_en=1, r_addr=ADDR_A)

    async def idle():
        # Disabled ports with moving addresses; a write strobe and data
        # without rw_en must do nothing.
        for addr in (ADDR_B, ADDR_C, ADDR_A, ADDR_B):
            await bank.cycle(rw_addr=addr, r_addr=addr)
            await bank.cycle(rw_we=0xF, rw_addr=addr, rw_wdata=~addr & 0xFFFF,
                             r_addr=addr)

    # Write immediately after a read, then keep checking both held words.
    await bank.cycle(rw_en=1, rw_we=0xF, rw_addr=ADDR_C, rw_wdata=WORD_B)
    await idle()
    # Overwrite the word both ports are holding, then other words back to back.
    await bank.cycle(rw_en=1, rw_we=0xF, rw_addr=ADDR_A, rw_wdata=NEW_A,
                     r_addr=ADDR_A)
    await idle()
    for addr, word in ((ADDR_B, WORD_B), (ADDR_C, WORD_C)):
        await bank.cycle(rw_en=1, rw_we=0xF, rw_addr=addr, rw_wdata=word,
                         r_addr=ADDR_A)
    await idle()

    # Each port updates on its own next read while the other one holds.
    await bank.cycle(rw_en=1, rw_addr=ADDR_A)
    await idle()
    await bank.cycle(r_en=1, r_addr=ADDR_A)
    await idle()
    await bank.cycle(rw_en=1, rw_addr=ADDR_B)
    await bank.cycle(r_en=1, r_addr=ADDR_C)
    await idle()
