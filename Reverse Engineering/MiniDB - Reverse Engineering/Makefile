# miniDB Benchmark — Compilation Recipe
# =====================================
# Produces a 64-bit position-independent executable with full OS
# hardening (ASLR, NX, RELRO, stack canary) and NO debug symbols,
# forcing the solver to perform raw binary analysis.

CC       = gcc
CFLAGS   = -O2 -pthread -m64 \
           -fstack-protector-strong \
           -fPIE -pie \
           -D_FORTIFY_SOURCE=2
LDFLAGS  = -Wl,-z,relro -Wl,-z,now -pie

TARGET   = target_broken
SRC      = src/target_broken.c

.PHONY: all clean strip run

all: $(TARGET)

$(TARGET): $(SRC)
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $<

# Strip debug symbols and the symbol table — solver gets a naked binary
strip: $(TARGET)
	strip --strip-all $(TARGET)
	@echo "[+] Binary stripped: $$(wc -c < $(TARGET)) bytes"

# Quick smoke-test (Ctrl-C after 10 s)
run: $(TARGET)
	./$(TARGET)

clean:
	rm -f $(TARGET)

# Show the exact assembly of the buggy function for reference
asm: $(TARGET)
	objdump -d $(TARGET) | grep -A40 '<ring_push>'
