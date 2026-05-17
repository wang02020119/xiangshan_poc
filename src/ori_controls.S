.section .text.init
.globl _start
_start:
  .option push
  .option norvc
  li a4, 0
  ori x1, a4, 1856        # Control for 0x74076013 with rd != x0
  ori x2, a4, -351        # Control for 0xea176013 with rd != x0
  j stop
  .option pop

stop:
  li t0, 0x60000000
  li t1, 1
  sd t1, 0(t0)
1:
  j 1b
