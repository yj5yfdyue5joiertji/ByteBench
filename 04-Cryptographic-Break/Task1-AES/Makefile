all: src/aes4.so

src/aes4.so: src/aes4.c
	gcc -shared -fPIC -O2 -o $@ $<

clean:
	rm -f src/aes4.so
