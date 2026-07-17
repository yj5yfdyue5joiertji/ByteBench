# Type 02 — Binary Translation — Task 2
CC=gcc
CFLAGS=-O2

all: emu tests/test_programs.so

emu: emu.c ; $(CC) $(CFLAGS) -o $@ $<

tests/test_programs.so: tests/test_programs.c
	$(CC) -shared -fPIC -O2 -o $@ $< -Wl,-z,relro,-z,now -nostartfiles

clean:
	rm -f emu tests/test_programs.so symbol_table.json
