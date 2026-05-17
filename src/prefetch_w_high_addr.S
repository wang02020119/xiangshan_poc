.section .text.init
.globl _start
_start:
  .option push
  .option norvc
  li a4, -1
  .word 0x00376013        # Spike: prefetch.w 0(a4), high invalid target
  j stop
  .option pop

stop:
  li t0, 0x60000000
  li t1, 1
  sd t1, 0(t0)
1:
  j 1b
