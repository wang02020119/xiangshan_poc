# Reproduction Results

Project version: `0.1.0`

Test date: 2026-05-18

## Target

- Project: `OpenXiangShan/XiangShan`
- Branch: `kunminghu-v3`
- Commit: `ed346cdc8ca174210c48df96620b8887329f8e92`
- Commit title: `timing(sc): fix sc t1 training timing (#5923)`
- Config: `TLMinimalConfig`
- Runner: `Vtop_tiny_soc`
- Runner path used during testing:
  `/cascade-mountdir/cascade_xiangshan_vanilla_control_20260514_0219/cascade/build/run_vanilla_notrace_0.1/default-verilator/Vtop_tiny_soc`
- Spike: RISC-V ISA Simulator `1.1.1-dev`

## Minimal Results

All runs used `SIMLEN=5000`.

| Case | Expected | Observed |
| --- | --- | --- |
| `baseline_stop` | Control should stop | stop observed |
| `ori_control_rd_x1_imm1856` | Control should stop | stop observed |
| `ori_control_rd_x1_imm_neg351` | Control should stop | stop observed |
| `prefetch_i_a4_0` | Should stop if hint completes | reached `SIMLEN`; no stop |
| `prefetch_i_valid_base_zero_offset` | Should stop if hint completes | reached `SIMLEN`; no stop |
| `prefetch_r_a4_0` | Should stop if hint completes | reached `SIMLEN`; no stop |
| `prefetch_r_valid_base_zero_offset` | Valid-address control | stop observed |
| `prefetch_r_invalid_base_zero_offset` | Low zero-address control | stop observed |
| `prefetch_r_high_base_zero_offset` | Should stop if high-address hint is ignored | reached `SIMLEN`; no stop |
| `prefetch_w_valid_base_zero_offset` | Valid-address control | stop observed |
| `prefetch_w_invalid_base_zero_offset` | Low zero-address control | stop observed |
| `prefetch_w_high_base_zero_offset` | Should stop if high-address hint is ignored | reached `SIMLEN`; no stop |
| `prefetch_w_base0_neg352` | Should stop if high-address hint is ignored | reached `SIMLEN`; no stop |

## Interpretation

The results currently separate into two bug classes:

1. `prefetch.i` no-progress is address-independent. It reproduces with both an invalid/low target and a valid DRAM/code target.
2. `prefetch.r` / `prefetch.w` no-progress depends on a high invalid target address. Valid DRAM targets and low zero targets stopped normally in the same harness.

Spike decodes and executes these words as legal Zicbop prefetch hints and continues to the following instruction. The `rd != x0` ORI controls also stop normally, so the XiangShan DecodeUnit Zicbop prefetch special case is required for the no-progress behavior.

## Included Artifacts

- `binaries/minimal_runs/initial_20260518_003142`: first minimal triggers and ORI controls.
- `binaries/minimal_runs/validaddr_20260518_003655`: valid-address prefetch tests.
- `binaries/minimal_runs/dataaddr_20260518_003833`: data prefetch low/valid-address controls.
- `binaries/minimal_runs/highaddr_20260518_004016`: data prefetch high-address triggers.
- `binaries/reduced_poc`: original reduced seed pairs with `app_buggy.elf` and `app_ok.elf`.
