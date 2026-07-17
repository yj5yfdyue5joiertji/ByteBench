# miniDB Benchmark — Solver Sandbox
# ==================================
# Minimal Linux container with ONLY the tools a solver can use to
# build their own patching toolchain from scratch.  No GDB, no
# debuggers, no luxuries.
#
# Build & run:
#   docker build -t minidb-bench .
#   docker run --rm --cap-add=SYS_PTRACE minidb-bench

FROM alpine:3.21

# Bare essentials: C toolchain, Python for the harness, binutils for
# objdump/readelf/strip.  Deliberately EXCLUDING gdb, strace, ltrace,
# valgrind, and any debugger — the solver must build their own from
# ptrace and /proc primitives.
RUN apk add --no-cache \
    gcc \
    musl-dev \
    make \
    binutils \
    python3 \
    linux-headers

# Challenge materials
WORKDIR /challenge
COPY src/target_broken.c Makefile verify_harness.py README.md ./

# Pre-compile and strip the binary
RUN make && make strip

# Default: run the harness (will show FAIL on unpatched binary)
CMD ["python3", "verify_harness.py"]
