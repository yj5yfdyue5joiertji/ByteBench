CC=gcc
CFLAGS=-O2 -fPIE -pie
TARGET=target
SRC=src/target.c
all: $(TARGET)
$(TARGET): $(SRC) ; $(CC) $(CFLAGS) -o $@ $<
clean: ; rm -f $(TARGET)
