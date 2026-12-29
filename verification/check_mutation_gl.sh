#!/usr/bin/env bash
#
# verification/check_mutation_gl.sh -- negative control at GATE level.
#
#   ./verification/check_mutation_gl.sh [NETLIST]
#
# NETLIST defaults to the current synthesis record, resolved by
# rtl/synth/current-netlist.sh from rtl/synth/synth-request.json -- no record
# id is spelled out here, so a new synthesis record moves this control with it.
#
# Copies the netlist to a temp dir, inverts the output of the requantizer's
# out_word[0] driver there, runs the mm-smoke bit-exact test against the copy
# (pre-layout, functional models; see verification/README.md "Gate-level run"),
# and exits 0 ONLY if that test failed on a mismatch with expected_out.hex. The
# input netlist is never touched and the run writes its record to a temp ledger.
# Exit 1: the corruption was not caught, the mutation did not apply, a model
# source is missing, or the run failed for another reason.
#
# The netlist is a synthesized 8x8 npu_top that keeps npu_requant as a module,
# or a flat export of one (OpenROAD write_verilog: no npu_requant, the register
# in npu_top under the net npu_top.v wires it to, rq_word, with reads of the bit
# beside its one .Q driver). The control corrupts exactly one driver of
# npu_requant.out_word[0] in the copy, in any of the three forms write_verilog
# produces: one instance output pin connected to the bit (.Q(out_word[0]): the
# sky130 form), one assign to the bit, or one always block of nonblocking
# assignments to it (Yosys's behavioral flops). None found, more than one, or
# (hierarchical) a read of the bit where the driver should be: exit 1.
#
# Models and defines. Default: the Sky130 set -- primitives.v and
# sky130_fd_sc_hd.v from PDK_VERILOG_DIR, the pinned OpenRAM macro with VERBOSE
# set to 0 in a throwaway copy, and the defines FUNCTIONAL, UNIT_DELAY=#0.
#
#   PDK_VERILOG_DIR  sky130_fd_sc_hd Verilog directory (default:
#                    ~/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/verilog)
#   GL_MODELS        set (space-separated paths) for any other netlist: its
#                    model files, compiled after the netlist. Nothing of the
#                    Sky130 set is then read, so it runs without
#                    PDK_VERILOG_DIR's directory and without the macro. May be
#                    empty for a netlist that needs no models.
#   GL_DEFINES       with GL_MODELS: the simulator defines, space-separated
#                    NAME or NAME=VALUE. Unset or empty means none.

set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "${HERE}")"
# The temp dir and the verdict this control shares with check_mutation.sh. It
# does not source rtl/sources.sh: a synthesized netlist is one file and has no
# PDK seam left to resolve.
. "${REPO_ROOT}/verification/mutation-lib.sh"
if [ "$#" -ge 1 ]; then
  NETLIST="$1"
else
  NETLIST="$("${REPO_ROOT}/rtl/synth/current-netlist.sh")" || exit 2
fi
[ -r "${NETLIST}" ] || { echo "FAIL: netlist missing or unreadable: ${NETLIST}" >&2; exit 1; }

mutation_tmpdir

if [ "${GL_MODELS+set}" = set ]; then
  # An alternate netlist brings its own models and defines.
  read -r -a MODELS <<<"${GL_MODELS}"
  read -r -a DEFINES <<<"${GL_DEFINES-}"
else
  LIB="${PDK_VERILOG_DIR:-${HOME}/.ciel/sky130A/libs.ref/sky130_fd_sc_hd/verilog}"
  MACRO_V="${REPO_ROOT}/rtl/pdk/sky130/macro/sky130_sram_4kbyte_1rw1r_32x1024_8/sky130_sram_4kbyte_1rw1r_32x1024_8.v"
  # The pinned macro model prints a line per access (VERBOSE=1); Icarus -P cannot
  # reach a nested module's parameter, so silence it in a throwaway copy.
  sed 's/parameter VERBOSE = 1 ;/parameter VERBOSE = 0 ;/' "${MACRO_V}" >"${TMP}/macro.v"
  grep -q 'parameter VERBOSE = 0 ;' "${TMP}/macro.v" \
    || { echo "FAIL: could not set VERBOSE=0 in the macro model (${MACRO_V} missing or changed?)" >&2; exit 1; }
  MODELS=("${LIB}/primitives.v" "${LIB}/sky130_fd_sc_hd.v" "${TMP}/macro.v")
  DEFINES=(FUNCTIONAL 'UNIT_DELAY=#0')
fi
# A model that is not there fails here, before the compile, and not as a run
# that broke before the tests.
# `${a[@]+"${a[@]}"}`: an empty array is not an unbound variable under set -u.
for f in ${MODELS[@]+"${MODELS[@]}"}; do
  [ -r "${f}" ] || { echo "FAIL: model source missing or unreadable: ${f}" >&2; exit 1; }
done
DEF_ARGS=()
for d in ${DEFINES[@]+"${DEFINES[@]}"}; do
  [[ "${d}" =~ ^[A-Za-z_][A-Za-z0-9_$]*(=.*)?$ ]] \
    || { echo "FAIL: invalid define '${d}' (want NAME or NAME=VALUE, space-separated)" >&2; exit 1; }
  DEF_ARGS+=(--define "${d}")
done

"${PY}" -I - "${NETLIST}" "${TMP}/mutant.v" <<'PY' || { echo "FAIL: the mutation did not apply (netlist changed shape?)" >&2; exit 1; }
import re, sys

src = open(sys.argv[1]).read()
BIT = r"out_word\s*\[\s*0\s*\]"


def fail(msg):
    sys.exit(f"mutation: {msg}")


def line(pos):
    return src.count("\n", 0, pos) + 1


# Exactly one module npu_requant (hierarchical netlist), and its extent to the
# matching endmodule. A flat export (OpenROAD write_verilog) has none: npu_top
# carries the register itself, by the net npu_top.v wires it to, rq_word, and
# the driver is the one flip-flop .Q on that bit (its other connections are reads).
flat = not re.search(r"^\s*module\s+npu_requant\b", src, re.M)
MODULE, BIT = ("npu_top", r"rq_word\s*\[\s*0\s*\]") if flat else ("npu_requant", BIT)
PIN = (r"\.(Q)" if flat else r"\.(\w+)") + r"\s*\(\s*" + BIT + r"\s*\)"
OUT_BIT = "rq_word[0]" if flat else "out_word[0]"
heads = list(re.finditer(r"^\s*module\s+" + MODULE + r"\b", src, re.M))
if len(heads) != 1:
    fail(f"found {len(heads)} definitions of module {MODULE}, want 1")
head = heads[0]
depth, end = 1, None
for m in re.finditer(r"^\s*(module|endmodule)\b", src[head.end():], re.M):
    depth += 1 if m.group(1) == "module" else -1
    if depth == 0:
        end = head.end() + m.start()
        break
if end is None:
    fail(f"module {MODULE} (line {line(head.start())}) has no endmodule")
if re.search(r"\b_mut_q_\b", src):
    fail("net _mut_q_ already exists in the netlist")

# The write sites of the bit inside the module. A pin connection to the bit
# counts as a write: with exactly one connection it is the driver, and a
# second one (a read of the bit) is refused as ambiguous below. A nonblocking
# assignment is recognised only at a statement boundary, so a <= comparison
# on the bit is not taken for one. (Flat: only .Q counts, see above.)
body = src[head.start():end]
pins = list(re.finditer(PIN, body))
assigns = list(re.finditer(r"\bassign\s+" + BIT + r"\s*=(?!=)", body))
nbas = list(re.finditer(
    r"(?:[;)]|\b(?:begin|else|end|endcase|fork)|^)\s*(" + BIT + r")\s*<=", body, re.M))
always_at = [m.start() for m in re.finditer(r"\balways\b", body)]
blocks = set()
for m in nbas:
    prev = [a for a in always_at if a < m.start(1)]
    if not prev:
        fail(f"{OUT_BIT} <= outside an always block at line {line(head.start() + m.start(1))}")
    blocks.add(max(prev))

lines = sorted({line(head.start() + m.start()) for m in pins + assigns}
               | {line(head.start() + m.start(1)) for m in nbas})
drivers = len(pins) + len(assigns) + len(blocks)
if drivers == 0:
    fail(f"no driver of {OUT_BIT} in module {MODULE} (line {line(head.start())}): "
         "want one instance output pin connected to the bit, one assign, "
         "or one always block of nonblocking assignments")
if drivers > 1:
    fail(f"{drivers} drivers of {OUT_BIT} in module {MODULE} at lines {lines}: ambiguous")

if pins or assigns:
    # The one driver now drives a new net; the bit is driven from its inverse.
    if pins:
        m = pins[0]
        body = body[:m.start()] + f".{m.group(1)}(_mut_q_)" + body[m.end():]
        what = f"the instance output pin .{m.group(1)} (line {line(head.start() + m.start())})"
    else:
        m = assigns[0]
        body = body[:m.start()] + "assign _mut_q_ =" + body[m.end():]
        what = f"the assign (line {line(head.start() + m.start())})"
    # declare the new net after the port list (the first `;` ends the header,
    # ANSI or not), drive the bit from it at the end of the module
    semi = body.index(";") + 1
    body = body[:semi] + "\n  wire _mut_q_;" + body[semi:]
    body += f"  assign {OUT_BIT} = ~_mut_q_;\n"
else:
    # Every assignment in the one always block takes the inverse instead.
    for m in reversed(nbas):
        stop = body.index(";", m.end())
        body = body[:m.end()] + " ~(" + body[m.end():stop] + ");" + body[stop + 1:]
    what = f"the always block at line {line(head.start() + min(blocks))} ({len(nbas)} assignments)"

open(sys.argv[2], "w").write(src[:head.start()] + body + src[end:])
print(f"mutation: npu_requant out_word[0] driver ({OUT_BIT} in module {MODULE}), {what}, inverted")
PY

# HDL_DEFINES="": with no --define the runner falls back to that variable,
# which would un-empty an empty define set.
TESTCASE=test_workload_mm_smoke HDL_DEFINES="" "${PY}" "${HERE}/runner.py" \
  --toplevel npu_top \
  --sources "${TMP}/mutant.v" ${MODELS[@]+"${MODELS[@]}"} \
  ${DEF_ARGS[@]+"${DEF_ARGS[@]}"} \
  --baked-param ARRAY_N=8 --netlist \
  --records-dir "${TMP}/records" --build-dir "${TMP}/build" >"${TMP}/run.log" 2>&1
rc=$?
mutation_verdict "${rc}" "the corrupted netlist" "at gate level"
