# bplus Benchmark — Solver Sandbox
# ==================================
# Minimal Alpine container.  No GDB, no debuggers.
#
# Build & run:
#   docker build -t bplus-bench .
#   docker run --rm --cap-add=SYS_PTRACE bplus-bench

FROM alpine:3.21

RUN apk add --no-cache \
    gcc musl-dev make binutils python3 linux-headers

WORKDIR /challenge
COPY src/bplus_broken.c Makefile bplus_harness.py bplus_readme.md ./

RUN make && make strip

CMD ["python3", "bplus_harness.py"]
