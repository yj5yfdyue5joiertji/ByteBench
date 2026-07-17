FROM alpine:3.21
RUN apk add --no-cache gcc musl-dev make binutils python3 py3-pip linux-headers
WORKDIR /challenge
COPY harness.py Makefile README.md ./
COPY src/ src/
RUN make
CMD ["python3", "harness.py", "./linker"]
