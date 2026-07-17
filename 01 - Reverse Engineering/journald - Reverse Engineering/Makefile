CC=gcc
CFLAGS=-O2 -m64 -fstack-protector-strong -fPIE -pie -D_FORTIFY_SOURCE=2 -pthread
LDFLAGS=-Wl,-z,relro -Wl,-z,now -pie
TARGET=journald_broken
SRC=src/journald_broken.c
all:$(TARGET)
$(TARGET):$(SRC) ; $(CC) $(CFLAGS) $(LDFLAGS) -o $@ $<
strip:$(TARGET) ; strip --strip-all $(TARGET)
clean: ; rm -f $(TARGET)
