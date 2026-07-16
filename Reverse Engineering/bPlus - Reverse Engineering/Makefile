CC       = gcc
CFLAGS   = -O2 -m64 -fstack-protector-strong -fPIE -pie -D_FORTIFY_SOURCE=2
LDFLAGS  = -Wl,-z,relro -Wl,-z,now -pie

TARGET   = bplus_broken
SRC      = src/bplus_broken.c

.PHONY: all clean strip

all: $(TARGET)

$(TARGET): $(SRC)
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $<

strip: $(TARGET)
	strip --strip-all $(TARGET)

clean:
	rm -f $(TARGET)
