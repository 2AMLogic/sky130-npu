#!/usr/bin/env python3
"""cec.py -- combinational equivalence of two npu_top netlists, cut at state.

    python3 cec.py GOLD.v GATE.v WORKDIR [--modules] [--mutate]

Default: both netlists are flattened and checked as one circuit. --modules (two
hierarchical netlists with the same modules and instance names) checks each
module by itself, its child instances cut like macros; every module equivalent
means the top is equivalent.

Every flip-flop and every SRAM macro pin is a cut point: a flip-flop's Q becomes
a primary input and its next state a primary output (dfxtp: D; edfxtp:
DE ? D : Q); a macro's output pins become primary inputs and its input pins
primary outputs. State is paired by public net name (flip-flops) and instance
name (macros). The two loop-free circuits then go to `yosys-abc cec`, which
pairs ports by name. "Equivalent" there, with a one-to-one pairing and the same
clock net on every flip-flop, proves the netlists are cycle-for-cycle
equivalent from any pair of matching states. Anything outside that model (other
sequential cells, an unpaired flip-flop, an undriven net) is an error.

--mutate is the negative control: one gate-side next-state output (the first
flip-flop of the first module that has one) is inverted before the check, which must then report NOT EQUIVALENT.

Exit 0: equivalent. Exit 1: not equivalent. Exit 2: the model does not apply.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PDK_ROOT = Path(os.environ.get("PDK_ROOT", Path.home() / ".ciel"))
LIB = PDK_ROOT / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
MACRO = "sky130_sram_4kbyte_1rw1r_32x1024_8"
BLACKBOX = HERE.parent / "20261115-sky130-hd" / f"{MACRO}_blackbox.v"
# --modules: every module keeps its boundary except the prefix adders klt's
# `arithmetic.adders` adds on one side, which are flattened into their parents.
PER_MODULE = "setattr -mod -set keep_hierarchy 1 *; setattr -mod -unset keep_hierarchy klt_add_*; "
FLOPS = {"sky130_fd_sc_hd__dfxtp_": False, "sky130_fd_sc_hd__edfxtp_": True}


def die(msg):
    print(f"cec: {msg}", file=sys.stderr)
    sys.exit(2)


def yosys(script, log):
    with open(log, "w") as out:
        if subprocess.run(["yosys", "-p", script], stdout=out, stderr=subprocess.STDOUT).returncode:
            die(f"yosys failed, see {log}")


def norm(name):
    return name.replace("/", ".").replace("\\", "")


def bit_names(mod):
    """signal bit -> set of public names it is known by."""
    names = {}
    for name, net in mod["netnames"].items():
        if net.get("hide_name"):
            continue
        width, base = len(net["bits"]), net.get("offset", 0)
        for i, bit in enumerate(net["bits"]):
            index = base + (width - 1 - i if net.get("upto") else i)
            label = norm(name) + (f"[{index}]" if width > 1 or base else "")
            names.setdefault(bit, set()).add(label)
    return names


def load(netlist, work, tag, modules):
    out = work / f"{tag}.json"
    yosys(f"read_liberty -lib {LIB}; read_verilog {BLACKBOX}; read_verilog {netlist}; "
          f"hierarchy -check -top npu_top; {PER_MODULE if modules else ''}flatten; "
          f"opt_clean; write_json {out}",
          work / f"{tag}.load.log")
    return json.loads(out.read_text())


def flops_of(mod):
    names = bit_names(mod)
    found = {}
    for inst, cell in mod["cells"].items():
        for prefix, enabled in FLOPS.items():
            if cell["type"].startswith(prefix):
                q = cell["connections"]["Q"][0]
                if q not in names:
                    die(f"flip-flop {inst}: Q has no public net name")
                found[inst] = (names[q], enabled)
    return found


def cut(mod, keys, boxes, mutate):
    """Replace state by ports, in place. keys: flip-flop instance -> paired name."""
    cells, ports = mod["cells"], mod["ports"]
    names = bit_names(mod)
    top = max(b for n in mod["netnames"].values() for b in n["bits"] if isinstance(b, int))
    top = max([top] + [b for c in cells.values() for bits in c["connections"].values()
                       for b in bits if isinstance(b, int)])
    clocks = {}

    def port(name, direction, bits):
        if name in ports:
            die(f"port name collision: {name}")
        ports[name] = {"direction": direction, "bits": bits}
        mod["netnames"][name] = {"hide_name": 0, "bits": bits, "attributes": {}}

    def new_cell(name, kind, inputs):
        nonlocal top
        top += 1
        cells[name] = {"hide_name": 0, "type": kind, "parameters": {}, "attributes": {},
                       "port_directions": {**{k: "input" for k in inputs}, "Y": "output"},
                       "connections": {**inputs, "Y": [top]}}
        return [top]

    for inst in list(cells):
        cell = cells[inst]
        con = cell["connections"]
        if inst in keys:
            key = keys[inst]
            del cells[inst]
            q, nxt = con["Q"], con["D"]
            if "DE" in con:
                nxt = new_cell(f"$next${key}", "$_MUX_", {"A": q, "B": con["D"], "S": con["DE"]})
            if mutate:
                nxt = new_cell("$mutation$", "$_NOT_", {"A": nxt})
                print(f"mutation: next state of {key} inverted")
                mutate = False
            port(f"q::{key}", "input", q)
            port(f"d::{key}", "output", nxt)
            clocks[key] = sorted(names.get(con["CLK"][0], {str(con["CLK"][0])}))
        elif cell["type"] in boxes:
            del cells[inst]
            # the child's type is part of the name: both sides must instantiate
            # the same module under the same instance name
            kind = hashlib.sha1(cell["type"].encode()).hexdigest()[:8]
            for pin, bits in con.items():
                direction = cell["port_directions"][pin]
                if direction not in ("input", "output"):
                    die(f"box {inst} pin {pin}: direction {direction}")
                for i, bit in enumerate(bits):
                    port(f"m::{kind}::{norm(inst)}::{pin}[{i}]",
                         "input" if direction == "output" else "output", [bit])
    return clocks


def blif(mod, work, tag):
    cut_json, out = work / f"{tag}.cut.json", work / f"{tag}.blif"
    # the -lib cell stubs in the JSON would collide with the functional cells
    cut_json.write_text(json.dumps({"modules": {"npu_top": mod}}))
    log = work / f"{tag}.blif.log"
    yosys(f"read_liberty -ignore_miss_func {LIB}; delete npu_top; read_json {cut_json}; "
          f"hierarchy -top npu_top; flatten; opt_clean -purge; check -assert; "
          f"techmap; opt_clean -purge; select -assert-none t:$_DFF* t:$_DLATCH* t:sky130*; "
          f"write_blif {out}", log)
    return out


def check(gold_mod, gate_mod, boxes, work, mutate):
    """One pair of modules. Returns (verdict, flip-flops, boxes cut, mutation used)."""
    work.mkdir(parents=True, exist_ok=True)
    mods = {"gold": gold_mod, "gate": gate_mod}
    flops = {t: flops_of(m) for t, m in mods.items()}
    by_name = {}
    for inst, (names, _) in flops["gate"].items():
        for name in names:
            by_name[name] = inst
    keys = {"gold": {}, "gate": {}}
    for inst, (names, enabled) in flops["gold"].items():
        partners = {by_name[n] for n in names if n in by_name}
        if len(partners) != 1:
            die(f"gold flip-flop {sorted(names)}: {len(partners)} partners in gate")
        partner = partners.pop()
        key = min(names & flops["gate"][partner][0])
        if partner in keys["gate"]:
            die(f"gate flip-flop {key} paired twice")
        keys["gold"][inst] = keys["gate"][partner] = key
    if len(keys["gate"]) != len(flops["gate"]):
        die(f"{len(flops['gate']) - len(keys['gate'])} gate flip-flops unpaired")

    mutate = mutate and bool(keys["gate"])
    clocks = {t: cut(mods[t], keys[t], boxes, mutate and t == "gate") for t in mods}
    nets = {t: {tuple(c) for c in clocks[t].values()} for t in clocks}
    # one clock net per side, and the two share a name (a flat export keeps
    # fewer of a net's aliases)
    if any(len(n) > 1 for n in nets.values()) or (
            nets["gold"] and not set(*nets["gold"]) & set(*nets["gate"])):
        die("flip-flops do not all share one clock net on both sides")

    ports = {t: sorted((n, p["direction"], len(p["bits"])) for n, p in m["ports"].items())
             for t, m in mods.items()}
    if ports["gold"] != ports["gate"]:
        die("port lists differ after the cut")
    n_boxes = len({n.split("::")[2] for n, _, _ in ports["gold"] if n.startswith("m::")})

    gold, gate = (blif(mods[t], work, t) for t in ("gold", "gate"))
    run = subprocess.run(["yosys-abc", "-c", f"cec -T 3600 {gold} {gate}"],
                         capture_output=True, text=True)
    lines = [l for l in run.stdout.splitlines() if "equivalent" in l.lower() or "undecided" in l.lower()]
    print("\n".join("  " + l for l in lines))
    if "Networks are equivalent" in run.stdout:
        verdict = True
    elif "NOT EQUIVALENT" in run.stdout:
        verdict = False
    else:
        die("cec gave no verdict")
    return verdict, len(keys["gold"]), n_boxes, mutate


def main():
    gold_v, gate_v, work = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    modules, mutate = "--modules" in sys.argv[4:], "--mutate" in sys.argv[4:]
    work.mkdir(parents=True, exist_ok=True)
    designs = {t: load(v, work, t, modules)["modules"]
               for t, v in (("gold", gold_v), ("gate", gate_v))}
    # A module is checked if it has logic; std cells and the macro are blackboxes.
    user = {t: {n for n, m in d.items() if "blackbox" not in m.get("attributes", {}) and not n.startswith("klt_add_")}
            for t, d in designs.items()}
    if user["gold"] != user["gate"]:
        die(f"module sets differ: {sorted(user['gold'] ^ user['gate'])}")
    boxes = user["gold"] | {MACRO}
    failed, total = [], 0
    for i, name in enumerate(sorted(user["gold"])):
        verdict, flops, n_boxes, used = check(designs["gold"][name], designs["gate"][name],
                                              boxes, work / f"m{i}", mutate)
        mutate = mutate and not used
        total += flops
        print(f"module {name}: {'equivalent' if verdict else 'NOT EQUIVALENT'}; "
              f"{flops} flip-flops, {n_boxes} boxed instances", flush=True)
        if not verdict:
            failed.append(name)
    if mutate:
        die("no flip-flop to mutate")
    print(f"{'NOT EQUIVALENT: ' + ', '.join(failed) if failed else 'EQUIVALENT'} "
          f"({len(user['gold'])} modules)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
