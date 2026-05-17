.section .text.init
.globl _start
_start:
  .option push
  .option norvc
  j stop

  .option pop

stop:
  li t0, 0x60000000
  li t1, 1
  sd t1, 0(t0)
1:
  j 1b

