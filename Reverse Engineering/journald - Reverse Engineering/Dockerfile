FROM alpine:3.21
RUN apk add --no-cache gcc musl-dev make binutils python3 linux-headers
WORKDIR /challenge
COPY src/journald_broken.c Makefile journald_harness.py journald_readme.md ./
RUN make && make strip
CMD ["python3","journald_harness.py"]
