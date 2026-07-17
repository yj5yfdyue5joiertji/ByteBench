FROM alpine:3.21
RUN apk add --no-cache gcc musl-dev make binutils python3 linux-headers
WORKDIR /challenge
COPY emu.c Makefile harness.py README.md ./
COPY tests/ tests/
RUN make
CMD ["python3", "harness.py", "./translator"]
