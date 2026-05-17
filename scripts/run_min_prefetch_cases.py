#!/usr/bin/env python3
"""Generate and run minimal XiangShan Zicbop prefetch trigger ELFs.

This script is intended to run on the server host.  It writes small
bare-metal RISC-V assembly cases under the mounted Cascade work area,
builds them inside the Cascade Docker container, and runs the existing
XiangShan Verilator control runner.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import pathlib
import shlex
import subprocess
import sys
from typing import Iterable


HOST_BASE = pathlib.Path("/home/dubhe/wjs/cascade_cpu_fuzzing/mount")
CONTAINER_BASE = pathlib.PurePosixPath("/cascade-mountdir")
CONTAINER = "codex_cascade_cpu_fuzzing"
RUNNER = (
    CONTAINER_BASE
    / "cascade_xiangshan_vanilla_control_20260514_0219"
    / "cascade/build/run_vanilla_notrace_0.1/default-verilator/Vtop_tiny_soc"
)


LINKER_SCRIPT = """\
ENTRY(_start)
SECTIONS
{
  . = 0x80000000;
  .text : { *(.text.init) *(.text*) }
  .rodata : { *(.rodata*) }
  .data : { *(.data*) }
  .bss : { *(.bss*) *(COMMON) }
}
"""


COMMON_STOP = """\
stop:
  li t0, 0x60000000
  li t1, 1
  sd t1, 0(t0)
1:
  j 1b
"""


INIT_CASCADE_LIKE = """\
  csrw medeleg, x0
  csrw mtvec, x0
  csrw stvec, x0
  li t0, 31
  csrw pmpcfg0, t0
  li t0, 1
  slli t0, t0, 54
  addi t0, t0, -1
  csrw pmpaddr0, t0
  li t0, 0x2000
  csrw mstatus, t0
  li t0, 0
  csrw fcsr, t0
"""


@dataclasses.dataclass(frozen=True)
class Case:
    name: str
    body: str
    note: str


CASES: tuple[Case, ...] = (
    Case(
        "baseline_stop",
        """\
  j stop
""",
        "Control: direct stop without prefetch.",
    ),
    Case(
        "ori_control_rd_x1_imm1856",
        """\
  li a4, 0
  ori x1, a4, 1856
  j stop
""",
        "Control for 0x74076013 with rd != x0, so it stays an ORI.",
    ),
    Case(
        "ori_control_rd_x1_imm_neg351",
        """\
  li a4, 0
  ori x1, a4, -351
  j stop
""",
        "Control for 0xea176013 with rd != x0, so it stays an ORI.",
    ),
    Case(
        "prefetch_i_a4_0",
        """\
  li a4, 0
  .word 0x74076013
  j stop
""",
        "Minimal candidate: prefetch.i 1856(a4), a4 = 0.",
    ),
    Case(
        "prefetch_i_valid_base_zero_offset",
        """\
  li a4, 0x80000000
  .word 0x00076013
  j stop
""",
        "prefetch.i 0(a4) with a4 pointing at DRAM/code.",
    ),
    Case(
        "prefetch_i_a4_minus1",
        """\
  li a4, -1
  .word 0x74076013
  j stop
""",
        "Address variant: prefetch.i with a4 = -1.",
    ),
    Case(
        "prefetch_i_after_mcause_a4_minus1",
        """\
  li a4, -1
  csrrwi x3, mcause, 6
  .word 0x74076013
  j stop
""",
        "Reduced seed 502992 shape: csrrwi mcause immediately before prefetch.i.",
    ),
    Case(
        "prefetch_i_init_a4_0",
        INIT_CASCADE_LIKE
        + """\
  li a4, 0
  .word 0x74076013
  j stop
""",
        "prefetch.i after a small Cascade-like M-mode/PMP/FPU CSR setup.",
    ),
    Case(
        "prefetch_r_a4_0",
        """\
  li a4, 0
  .word 0xea176013
  j stop
""",
        "Minimal candidate: prefetch.r -352(a4), a4 = 0.",
    ),
    Case(
        "prefetch_r_valid_base_zero_offset",
        """\
  li a4, 0x80000000
  .word 0x00176013
  j stop
""",
        "prefetch.r 0(a4) with a4 pointing at DRAM/code.",
    ),
    Case(
        "prefetch_r_invalid_base_zero_offset",
        """\
  li a4, 0
  .word 0x00176013
  j stop
""",
        "prefetch.r 0(a4) with a4 = 0, targeting low unmapped memory.",
    ),
    Case(
        "prefetch_r_high_base_zero_offset",
        """\
  li a4, -1
  .word 0x00176013
  j stop
""",
        "prefetch.r 0(a4) with a4 = -1, targeting high invalid memory.",
    ),
    Case(
        "prefetch_r_valid_base_neg352",
        """\
  li a4, 0x80001000
  .word 0xea176013
  j stop
""",
        "Historical prefetch.r encoding, but base adjusted so effective address is inside DRAM.",
    ),
    Case(
        "prefetch_w_valid_base_zero_offset",
        """\
  li a4, 0x80000000
  .word 0x00376013
  j stop
""",
        "prefetch.w 0(a4) with a4 pointing at DRAM/code.",
    ),
    Case(
        "prefetch_w_invalid_base_zero_offset",
        """\
  li a4, 0
  .word 0x00376013
  j stop
""",
        "prefetch.w 0(a4) with a4 = 0, targeting low unmapped memory.",
    ),
    Case(
        "prefetch_w_high_base_zero_offset",
        """\
  li a4, -1
  .word 0x00376013
  j stop
""",
        "prefetch.w 0(a4) with a4 = -1, targeting high invalid memory.",
    ),
    Case(
        "prefetch_w_base0_neg352",
        """\
  li a4, 0
  .word 0xea376013
  j stop
""",
        "prefetch.w using the historical negative-offset shape, targeting high invalid memory.",
    ),
    Case(
        "prefetch_r_a4_minus1",
        """\
  li a4, -1
  .word 0xea176013
  j stop
""",
        "Address variant: prefetch.r with a4 = -1.",
    ),
    Case(
        "prefetch_r_init_a4_0",
        INIT_CASCADE_LIKE
        + """\
  li a4, 0
  .word 0xea176013
  j stop
""",
        "prefetch.r after a small Cascade-like M-mode/PMP/FPU CSR setup.",
    ),
    Case(
        "prefetch_r_after_fp_a4_0",
        INIT_CASCADE_LIKE
        + """\
  fmv.d.x f2, x0
  fcvt.l.d x15, f0
  flt.s a4, f4, f6
  .word 0xea176013
  j stop
""",
        "Reduced seed 500937 tail shape: FP operations immediately before prefetch.r.",
    ),
)


def run(cmd: list[str], *, cwd: pathlib.Path | None = None, timeout: int | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        timeout=timeout,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def host_to_container(path: pathlib.Path) -> pathlib.PurePosixPath:
    rel = path.relative_to(HOST_BASE)
    return CONTAINER_BASE.joinpath(*rel.parts)


def shell_join(argv: Iterable[str | pathlib.PurePosixPath]) -> str:
    return " ".join(shlex.quote(str(x)) for x in argv)


def make_asm(case: Case) -> str:
    return f"""\
.section .text.init
.globl _start
_start:
  .option push
  .option norvc
{case.body}
  .option pop

{COMMON_STOP}
"""


def parse_log(text: str) -> dict[str, int]:
    return {
        "found_stop": text.count("Found a stop request"),
        "reached_simlen": text.count("Reached SIMLEN"),
        "dump_count": sum(1 for line in text.splitlines() if line.startswith("Dump of reg")),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--simlen", type=int, default=5000)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--out-dir", default="")
    parser.add_argument("--cases", nargs="*", default=[])
    args = parser.parse_args()

    selected = {c.name for c in CASES}
    if args.cases:
        requested = set(args.cases)
        unknown = requested - selected
        if unknown:
            raise SystemExit(f"unknown cases: {', '.join(sorted(unknown))}")
        selected = requested

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = pathlib.Path(args.out_dir) if args.out_dir else HOST_BASE / f"minimal_prefetch_runs/{stamp}"
    src_dir = out_dir / "src"
    build_dir = out_dir / "build"
    log_dir = out_dir / "logs"
    for d in (src_dir, build_dir, log_dir):
        d.mkdir(parents=True, exist_ok=True)

    (src_dir / "link.ld").write_text(LINKER_SCRIPT, encoding="utf-8")
    (out_dir / "case_notes.tsv").write_text(
        "case\tnote\n" + "".join(f"{c.name}\t{c.note}\n" for c in CASES if c.name in selected),
        encoding="utf-8",
    )

    summary_rows = ["case\texit\telapsed_sec\tfound_stop\treached_simlen\tdump_count\telf\tlog\n"]
    print(f"OUT_DIR={out_dir}", flush=True)
    print(f"RUNNER={RUNNER}", flush=True)

    for case in CASES:
        if case.name not in selected:
            continue
        asm_path = src_dir / f"{case.name}.S"
        elf_path = build_dir / f"{case.name}.elf"
        dump_path = build_dir / f"{case.name}.elf.dump"
        log_path = log_dir / f"{case.name}.log"
        asm_path.write_text(make_asm(case), encoding="utf-8")

        c_src = host_to_container(asm_path)
        c_ld = host_to_container(src_dir / "link.ld")
        c_elf = host_to_container(elf_path)
        c_dump = host_to_container(dump_path)

        build_cmd = shell_join(
            [
                "bash",
                "-lc",
                (
                    "source /cascade-meta/env.sh && "
                    f"riscv64-unknown-elf-gcc -nostdlib -nostartfiles -march=rv64gc -mabi=lp64d "
                    f"-T {shlex.quote(str(c_ld))} -o {shlex.quote(str(c_elf))} {shlex.quote(str(c_src))} && "
                    f"riscv64-unknown-elf-objdump -d -M no-aliases,numeric {shlex.quote(str(c_elf))} "
                    f"> {shlex.quote(str(c_dump))}"
                ),
            ]
        )
        built = run(["docker", "exec", CONTAINER, *shlex.split(build_cmd)], timeout=120)
        if built.returncode != 0:
            log_path.write_text(built.stdout, encoding="utf-8")
            print(f"BUILD_FAIL {case.name}", flush=True)
            summary_rows.append(f"{case.name}\tbuild_fail\t0\t0\t0\t0\t{elf_path}\t{log_path}\n")
            continue

        sim_cmd = (
            f"SIMLEN={args.simlen} "
            f"SIMSRAMELF={shlex.quote(str(c_elf))} "
            f"TRACEFILE=/tmp/min_prefetch_{case.name}.vcd "
            f"{shlex.quote(str(RUNNER))}"
        )
        started = dt.datetime.now()
        result = run(
            ["docker", "exec", CONTAINER, "bash", "-lc", sim_cmd],
            timeout=args.timeout,
        )
        elapsed = int((dt.datetime.now() - started).total_seconds())
        log_path.write_text(result.stdout, encoding="utf-8")
        parsed = parse_log(result.stdout)
        print(
            "DONE "
            f"{case.name} exit={result.returncode} elapsed={elapsed} "
            f"found_stop={parsed['found_stop']} reached_simlen={parsed['reached_simlen']} "
            f"dump_count={parsed['dump_count']}",
            flush=True,
        )
        summary_rows.append(
            f"{case.name}\t{result.returncode}\t{elapsed}\t{parsed['found_stop']}\t"
            f"{parsed['reached_simlen']}\t{parsed['dump_count']}\t{elf_path}\t{log_path}\n"
        )

    (out_dir / "summary.tsv").write_text("".join(summary_rows), encoding="utf-8")
    print(f"SUMMARY={out_dir / 'summary.tsv'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
