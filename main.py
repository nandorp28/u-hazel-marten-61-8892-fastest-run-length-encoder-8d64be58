import os

# Run-length encoder using whole-buffer C operations.
#
# Read the input as one little-endian integer and XOR it with itself
# shifted by one byte: each resulting byte is the XOR of neighbouring
# letters, zero exactly where a run continues.  Folding those bytes
# down to their low bit gives E, a 0/1 byte per position marking
# "the next letter is the same".  From E, doubling steps count how
# far each run continues (capped at 9), so '1' plus that count is the
# run-length digit at every position (':' for a run of 10+).  Masking
# letters and digits down to run starts and interleaving them gives
# the answer padded with zero bytes; one translate deletes the
# padding, and runs of 10+ are patched with their true length.


def encode(data):
    n = len(data)
    if n == 1:
        return data + b"1"
    if data[:1] * n == data:
        return data[:1] + str(n).encode()

    a = int.from_bytes(data, "little")
    x = a ^ int.from_bytes(data[1:], "little")
    xm = x.to_bytes(n, "little")
    if b"\x00" not in xm:
        # Every run has length 1.
        out = bytearray(2 * n)
        out[::2] = data
        out[1::2] = b"1" * n
        return bytes(out)

    mask01 = int.from_bytes(b"\x01" * n, "little")
    y = x | (x >> 1)
    y = y | (y >> 2)
    y = y | (y >> 4)
    e = mask01 ^ (y & mask01)
    # Start-of-run mask: byte 0, plus every position after a boundary.
    start = 1 | (((mask01 ^ e) << 8) & mask01)
    start255 = start * 255

    if b"\x00" * 5 in xm:
        # Count continuing letters per position, capped at 8, by
        # doubling: a holds the count capped at 2, then 4, then 8.
        # The mask term adds the next block's count only where the
        # current block is full (its top bit set).  One extra step
        # distinguishes a run of 9 from a run of 10+.
        count = e + (e & (e >> 8))
        count += (count >> 16) & (((count >> 1) & mask01) * 255)
        count += (count >> 32) & (((count >> 2) & mask01) * 255)
        digits = mask01 * 49 + count + (((count >> 3) & mask01) & (e >> 64))
    else:
        # No run reaches 6, so three AND terms give every digit.
        digits = mask01 * 49 + e
        term = e
        shifted = e
        for _ in range(3):
            shifted >>= 8
            term &= shifted
            digits += term

    out = bytearray(2 * n)
    out[::2] = (a & start255).to_bytes(n, "little")
    out[1::2] = (digits & start255).to_bytes(n, "little")
    base = out.translate(None, b"\x00")

    if b":" not in base:
        return base
    if b"\x00" * 10 not in xm:
        # Every long run is exactly 10 long.
        return base.replace(b":", b"10")

    # Patch each run of 10+ with its true length.  Such a run shows
    # as nine zero bytes in xm starting at the run start; the next
    # start byte bounds it.
    sb = start.to_bytes(n, "little")
    pieces = base.split(b":")
    lengths = []
    pos = 0
    z9 = b"\x00" * 9
    while True:
        pos = xm.find(z9, pos)
        if pos < 0:
            break
        if xm[pos + 9] != 0:
            lengths.append(b"10")
            pos += 10
        else:
            nxt = sb.find(b"\x01", pos + 1)
            if nxt < 0:
                nxt = n
            lengths.append(str(nxt - pos).encode())
            pos = nxt
    merged = [None] * (2 * len(pieces) - 1)
    merged[::2] = pieces
    merged[1::2] = lengths
    return b"".join(merged)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    fd = os.open(in_dir + "/" + name, os.O_RDONLY)
    data = os.read(fd, 1000002)
    if data[-1:] == b"\n":
        data = data[:-1]
        if data[-1:] == b"\r":
            data = data[:-1]
    stem = name[:-3] if name.endswith(".in") else name
    fd = os.open(out_dir + "/" + stem + ".out",
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    # Unbuffered write; process exit closes both files.
    os.write(fd, encode(data))


main()
