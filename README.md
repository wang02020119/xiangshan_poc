# XiangShan Zicbop Prefetch PoC

Version: `0.1.0`

This repository contains minimal proof-of-concept programs and prebuilt ELF artifacts for XiangShan Zicbop software prefetch no-progress behavior.

## Tested Target

- Project: `OpenXiangShan/XiangShan`
- Branch: `kunminghu-v3`
- Commit: `ed346cdc8ca174210c48df96620b8887329f8e92`
- Commit title: `timing(sc): fix sc t1 training timing (#5923)`
- Config: `TLMinimalConfig`
- Simulator: Verilator runner `Vtop_tiny_soc`
- Spike reference: RISC-V ISA Simulator `1.1.1-dev`
- Test date: 2026-05-18

## Summary

Two no-progress trigger classes were minimized:

1. `prefetch.i` no-progress, address-independent.
2. `prefetch.r` / `prefetch.w` no-progress when the target is a high invalid address.

These are legal RISC-V Zicbop prefetch hint encodings. Spike decodes them as prefetch hints and continues execution. The XiangShan RTL reaches `SIMLEN` without reaching the final stop MMIO request.

## Minimal Triggers

### `prefetch.i`

```asm
li a4, 0
.word 0x74076013        # Spike: prefetch.i 1856(a4)
j stop
```

This also reproduces with a valid target address:

```asm
li a4, 0x80000000
.word 0x00076013        # Spike: prefetch.i 0(a4)
j stop
```

### `prefetch.r`

```asm
li a4, -1
.word 0x00176013        # Spike: prefetch.r 0(a4), high invalid target
j stop
```

Historical reduced trigger:

```asm
li a4, 0
.word 0xea176013        # Spike: prefetch.r -352(a4)
j stop
```

### `prefetch.w`

```asm
li a4, -1
.word 0x00376013        # Spike: prefetch.w 0(a4), high invalid target
j stop
```

## Expected Output

For triggering cases:

```text
Reached SIMLEN (4995 cycles). Stopping.
Testbench complete!
```

For controls:

```text
Found a stop request. Stopping the benchmark after 50 more ticks.
Testbench complete!
```

## Repository Layout

```text
src/
  Minimal standalone assembly sources and linker script.

scripts/
  run_min_prefetch_cases.py
  Script used to generate and run the minimal ELF corpus.

binaries/minimal_runs/
  Prebuilt minimal ELF files, objdump output, run logs, and summary TSV files.

binaries/reduced_poc/
  Original reduced Cascade PoC pairs:
  app_buggy.elf keeps the trigger instruction.
  app_ok.elf replaces the trigger with a direct jump to the final block.

docs/results.md
  Consolidated result table and interpretation.
```

## Reproducing

The original test environment used the Cascade container and an existing XiangShan Verilator runner:

```bash
docker exec codex_cascade_cpu_fuzzing bash -lc '
SIMLEN=5000 \
SIMSRAMELF=/cascade-mountdir/minimal_prefetch_runs/initial_20260518_003142/build/prefetch_i_a4_0.elf \
TRACEFILE=/tmp/prefetch_i_a4_0.vcd \
/cascade-mountdir/cascade_xiangshan_vanilla_control_20260514_0219/cascade/build/run_vanilla_notrace_0.1/default-verilator/Vtop_tiny_soc
'
```

To rebuild the minimal ELF corpus in the same server/container environment:

```bash
python3 scripts/run_min_prefetch_cases.py --simlen 5000
```

The script expects:

- host mount base: `/home/dubhe/wjs/cascade_cpu_fuzzing/mount`
- container mount base: `/cascade-mountdir`
- container name: `codex_cascade_cpu_fuzzing`

Adjust those constants in the script if your environment differs.

## Public References

- <https://github.com/OpenXiangShan/XiangShan/issues/5960>
- <https://github.com/OpenXiangShan/XiangShan/issues/5916>
