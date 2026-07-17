CC=gcc
CFLAGS=-shared -fPIC -O2
LDFLAGS=-Wl,-z,relro,-z,now 
TARGET=libtest.so
SRC=src/libtest.c
all:$(TARGET)
$(TARGET):$(SRC) ; $(CC) $(CFLAGS) $(LDFLAGS) -o $@ $<
clean: ; rm -f $(TARGET) symbol_table.json
