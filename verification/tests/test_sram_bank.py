"""Read-hold contract of ``npu_sram_bank`` (the PDK seam), on its own ports.

The wrapper's header promises that read data holds until the next enabled read
on that port. A Wishbone master samples only in the ACK cycle, so ``npu_top``
tests cannot see this; these drive the bank directly. Run with
``--toplevel npu_sram_bank``, once on the behavioral body and once with
``--define NPU_SRAM_MACRO`` plus the macro's Verilog model (check-all.sh).
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

ADDR_A, ADDR_B, ADDR_C = 0x005, 0x2AA, 0x3F0
WORD_A, WORD_B, WORD_C = 0x1234ABCD, 0xEDCB5432, 0x0F0F9696
HOLD_CYCLES = 4


async def setup(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for sig in (dut.rw_en, dut.rw_we, dut.rw_addr, dut.rw_wdata, dut.r_en,
                dut.r_addr):
        sig.value = 0
    await FallingEdge(dut.clk)
    for addr, word in ((ADDR_A, WORD_A), (ADDR_B, WORD_B)):
        await cycle(dut, rw_en=1, rw_we=0xF, rw_addr=addr, rw_wdata=word)


async def cycle(dut, **inputs):
    """Drive the named inputs (others 0) for one clock cycle.

    Returns ``(rw_rdata, r_rdata)`` as sampled by the rising edge that ends the
    cycle, i.e. the data belonging to the reads of the cycle before.
    """
    for name in ("rw_en", "rw_we", "rw_addr", "rw_wdata", "r_en", "r_addr"):
        getattr(dut, name).value = inputs.get(name, 0)
    await RisingEdge(dut.clk)
    data = (dut.rw_rdata.value, dut.r_rdata.value)
    await FallingEdge(dut.clk)
    return data


def expect(value, want, what):
    assert value.is_resolvable and int(value) == want, \
        f"{what}: read {value}, want {want:#010x}"


@cocotb.test()
async def test_rw_port_read_data_holds(dut):
    """RW port: held with en low, address moving, and across writes."""
    await setup(dut)
    await cycle(dut, rw_en=1, rw_addr=ADDR_A)
    for i in range(HOLD_CYCLES):
        rw, _ = await cycle(dut, rw_addr=ADDR_B)
        expect(rw, WORD_A, f"rw_rdata {i + 1} cycles after the read")
    # A write is not a read: neither one elsewhere nor one over the word just
    # read may disturb the held data.
    for addr in (ADDR_C, ADDR_A):
        rw, _ = await cycle(dut, rw_en=1, rw_we=0xF, rw_addr=addr, rw_wdata=WORD_C)
        expect(rw, WORD_A, f"rw_rdata during a write to {addr:#x}")
        rw, _ = await cycle(dut, rw_addr=ADDR_B)
        expect(rw, WORD_A, f"rw_rdata after a write to {addr:#x}")
    # A write in the cycle right after a read, when the data is first due.
    await cycle(dut, rw_en=1, rw_addr=ADDR_B)
    rw, _ = await cycle(dut, rw_en=1, rw_we=0xF, rw_addr=ADDR_C, rw_wdata=WORD_A)
    expect(rw, WORD_B, "rw_rdata with a write right behind the read")
    for i in range(HOLD_CYCLES):
        rw, _ = await cycle(dut, rw_addr=ADDR_A)
        expect(rw, WORD_B, f"rw_rdata {i + 1} cycles after that write")


@cocotb.test()
async def test_r_port_read_data_holds(dut):
    """R port: held with en low, address moving, and across RW port traffic."""
    await setup(dut)
    await cycle(dut, r_en=1, r_addr=ADDR_A)
    for i in range(HOLD_CYCLES):
        _, r = await cycle(dut, r_addr=ADDR_B)
        expect(r, WORD_A, f"r_rdata {i + 1} cycles after the read")
    # Overwrite the word that was read, then read something on the RW port.
    for what, inputs in (
            ("a write over the word", dict(rw_en=1, rw_we=0xF, rw_addr=ADDR_A,
                                           rw_wdata=WORD_C)),
            ("an RW-port read", dict(rw_en=1, rw_addr=ADDR_B))):
        _, r = await cycle(dut, r_addr=ADDR_B, **inputs)
        expect(r, WORD_A, f"r_rdata during {what}")
        _, r = await cycle(dut, r_addr=ADDR_B)
        expect(r, WORD_A, f"r_rdata after {what}")
