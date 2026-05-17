.section .text.init
.globl _start
_start:
  .option push
  .option norvc
  li a4, 0x80000000
  .word 0x00076013        # Spike: prefetch.i 0(a4)
  j stop
  .option pop

stop:
  li t0, 0x60000000
  li t1, 1
  sd t1, 0(t0)
1:
  j 1b
