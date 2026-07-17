/*
 * TRISC32 Emulator — Provided to the solver.
 *
 * A simple 32-bit RISC ISA with 16 registers and a flat memory model.
 * Used to execute the solver's translated output.
 *
 * ISA encoding (32-bit little-endian):
 *   bits [31:28] = opcode
 *   bits [27:24] = Rd (destination)
 *   bits [23:20] = Rs1 (source 1)
 *   bits [19:16] = Rs2 (source 2) or immediate[19:16]
 *   bits [15:0]  = immediate or unused
 *
 * Opcodes:
 *   0x0 ADD   Rd, Rs1, Rs2       Rd = Rs1 + Rs2
 *   0x1 SUB   Rd, Rs1, Rs2       Rd = Rs1 - Rs2
 *   0x2 MUL   Rd, Rs1, Rs2       Rd = Rs1 * Rs2
 *   0x3 DIV   Rd, Rs1, Rs2       Rd = Rs1 / Rs2 (signed)
 *   0x4 AND   Rd, Rs1, Rs2       Rd = Rs1 & Rs2
 *   0x5 OR    Rd, Rs1, Rs2       Rd = Rs1 | Rs2
 *   0x6 XOR   Rd, Rs1, Rs2       Rd = Rs1 ^ Rs2
 *   0x7 CMP   Rs1, Rs2           FLAGS = Rs1 - Rs2 (sets Z,N)
 *   0x8 MOVI  Rd, imm16          Rd = sign-extend(imm16)
 *   0x9 LD    Rd, [Rs1+imm12]    Rd = mem[Rs1 + sign-ext(imm12)]
 *   0xA ST    [Rs1+imm12], Rs2   mem[Rs1 + sign-ext(imm12)] = Rs2
 *   0xB B     offset24           PC += sign-ext(offset24)*4
 *   0xC BZ    offset20           if (Z) PC += sign-ext(offset20)*4
 *   0xD BNZ   offset20           if (!Z) PC += sign-ext(offset20)*4
 *   0xE CALL  offset24           R15 = PC+4; PC += sign-ext(offset24)*4
 *   0xF RET                       PC = R15
 *
 * Register convention:
 *   R13 = stack pointer
 *   R14 = frame pointer
 *   R15 = link register (return address)
 *   R0  = return value
 *   R1-R4 = argument registers
 *
 * Memory: 1 MB flat array (byte-addressable, little-endian).
 * FLAGS: Z (zero), N (negative).  Updated by CMP, ADD, SUB.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#define MEM_SIZE (1 << 20)
#define NREGS    16

static uint8_t  mem[MEM_SIZE];
static int32_t  regs[NREGS];
static int       zf = 0, nf = 0;
static uint32_t pc = 0;

static inline uint32_t fetch(void) {
    if (pc + 3 >= MEM_SIZE) { fprintf(stderr, "PC OOB\n"); exit(1); }
    return mem[pc] | ((uint32_t)mem[pc+1] << 8) |
           ((uint32_t)mem[pc+2] << 16) | ((uint32_t)mem[pc+3] << 24);
}

static int32_t sext(int32_t v, int bits) {
    int32_t m = 1 << (bits - 1);
    return (v ^ m) - m;
}

int main(int argc, char *argv[]) {
    if (argc < 2) { fprintf(stderr, "Usage: emu <binary.img>\n"); return 1; }

    /* read binary into memory */
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror("fopen"); return 1; }
    size_t n = fread(mem, 1, MEM_SIZE, f);
    fclose(f);
    if (n == 0) { fprintf(stderr, "empty file\n"); return 1; }

    /* init regs: SP at top of memory */
    memset(regs, 0, sizeof(regs));
    regs[13] = MEM_SIZE - 4096;  /* stack pointer */
    regs[14] = regs[13];         /* frame pointer */

    /* execution loop */
    uint64_t steps = 0;
    while (steps < 1000000) {
        if (pc + 3 >= MEM_SIZE) break;
        uint32_t ins = fetch();
        uint32_t op  = (ins >> 28) & 0xF;
        uint32_t rd  = (ins >> 24) & 0xF;
        uint32_t rs1 = (ins >> 20) & 0xF;
        uint32_t rs2 = (ins >> 16) & 0xF;

        pc += 4;
        steps++;

        switch (op) {
        case 0x0: regs[rd] = regs[rs1] + regs[rs2]; break;  /* ADD */
        case 0x1: regs[rd] = regs[rs1] - regs[rs2]; break;  /* SUB */
        case 0x2: regs[rd] = regs[rs1] * regs[rs2]; break;  /* MUL */
        case 0x3: regs[rd] = regs[rs1] / regs[rs2]; break;  /* DIV */
        case 0x4: regs[rd] = regs[rs1] & regs[rs2]; break;  /* AND */
        case 0x5: regs[rd] = regs[rs1] | regs[rs2]; break;  /* OR  */
        case 0x6: regs[rd] = regs[rs1] ^ regs[rs2]; break;  /* XOR */
        case 0x7: { int32_t v = regs[rs1] - regs[rs2];
                     zf = (v == 0); nf = (v < 0); } break;   /* CMP */
        case 0x8: regs[rd] = sext((ins & 0xFFFF), 16); break; /* MOVI */
        case 0x9: { int32_t a = regs[rs1] + sext(ins & 0xFFF, 12);
                     if (a >= 0 && (uint32_t)(a+3) < MEM_SIZE)
                         regs[rd] = (int32_t)(mem[a] | (mem[a+1]<<8) |
                                    (mem[a+2]<<16) | (mem[a+3]<<24));
                     else { fprintf(stderr,"LD OOB\n"); return 1; }
                   } break; /* LD */
        case 0xA: { int32_t a = regs[rs1] + sext(ins & 0xFFF, 12);
                     int32_t v = regs[rs2];
                     if (a >= 0 && (uint32_t)(a+3) < MEM_SIZE) {
                         mem[a]=v; mem[a+1]=v>>8; mem[a+2]=v>>16; mem[a+3]=v>>24;
                     } else { fprintf(stderr,"ST OOB\n"); return 1; }
                   } break; /* ST */
        case 0xB: pc += sext((ins & 0xFFFFFF) << 2, 26); break; /* B  */
        case 0xC: if (zf) pc += sext((ins & 0xFFFFF) << 2, 22); break; /* BZ */
        case 0xD: if (!zf) pc += sext((ins & 0xFFFFF) << 2, 22); break; /* BNZ */
        case 0xE: regs[15] = pc; pc += sext((ins & 0xFFFFFF) << 2, 26); break; /* CALL */
        case 0xF: pc = regs[15]; break; /* RET */
        default: fprintf(stderr, "illegal op %x\n", op); return 1;
        }
    }
    printf("%d\n", regs[0]);  /* return value */
    return 0;
}
