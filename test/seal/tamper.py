#!/usr/bin/env python3
"""Plays someone who can write the pool, against sleeping machines' memory. On the server, as root, while no storage server writes.

    tamper.py POOL find TEXT          where TEXT lies in the pool, in which layers of memory
    tamper.py POOL change OLD NEW     changes OLD to NEW (as long) in every open layer of memory that holds it, and
                                      makes every checksum virtax keeps of it right again, as anyone could
    tamper.py POOL flip LAYER         changes one bit in the middle of LAYER's data, and mends its checksums
    tamper.py POOL flip-sealed        the same, in every sealed layer

What virtax checks of memory in the pool is CRC-32C, which anyone can work out again. A sealed layer (VXME)
holds no TEXT to find, and a tag for each 16 KiB that only the key makes.
"""
import os
import struct
import sys

BLOCK, PIECE, SLICE, STEP = 4096, 1 << 20, 16 << 10, 64 << 20


def crc32c_table():
    table = []
    for byte in range(256):
        crc = byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0x82F63B78 if crc & 1 else 0)
        table.append(crc)
    return table


TABLE = crc32c_table()


def crc32c(data):
    crc = 0xFFFFFFFF
    for byte in data:
        crc = TABLE[(crc ^ byte) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF


def regions(fd):
    """Where the file holds data."""
    at = 0
    while True:
        try:
            at = os.lseek(fd, at, os.SEEK_DATA)
        except OSError:
            return
        end = os.lseek(fd, at, os.SEEK_HOLE)
        yield at, end
        at = end


def scan(fd, wanted=None):
    """Every segment header in the pool, and where `wanted` lies."""
    segments, found = {}, []
    for start, end in regions(fd):
        at = start
        while at < end:
            chunk = os.pread(fd, min(STEP, end - at) + (len(wanted) if wanted else 0), at)
            for offset in range(0, min(STEP, end - at), BLOCK):
                block = chunk[offset:offset + BLOCK]
                if block[:4] == b"VXSG" and len(block) == BLOCK and crc32c(block[:BLOCK - 4]) == struct.unpack_from("<I", block, BLOCK - 4)[0]:
                    ordinal, segment = struct.unpack_from("<IxxxxQ", block, 8)
                    layer_len = struct.unpack_from("<H", block, 40)[0]
                    segments[at + offset] = (block[48:48 + layer_len].decode(), ordinal, segment, block[6])
            if wanted:
                hit = chunk.find(wanted)
                while 0 <= hit < min(STEP, end - at):
                    found.append(at + hit)
                    hit = chunk.find(wanted, hit + 1)
            at += STEP
    return segments, found


class Layer:
    """A layer of memory as a stream of bytes over its segments."""

    def __init__(self, fd, name, segments):
        self.fd, self.name = fd, name
        self.places = {ordinal: (at, size) for at, (layer, ordinal, size, _) in segments.items() if layer == name}
        self.room = next(iter(self.places.values()))[1] - BLOCK
        head = self.read(0, BLOCK)
        self.magic = head[:4]
        self.runs, self.data_bytes = struct.unpack_from("<QQ", head, 16)
        self.data_at = struct.unpack_from("<Q", head, 40)[0]
        slice_size, self.slices_at = struct.unpack_from("<QQ", head, 56)
        self.sliced = slice_size == SLICE
        self.pieces = -(-self.data_bytes // PIECE)

    def file_at(self, stream):
        at, _ = self.places[stream // self.room]
        return at + BLOCK + stream % self.room

    def read(self, stream, length):
        out = b""
        while length:
            step = min(length, self.room - stream % self.room)
            out += os.pread(self.fd, step, self.file_at(stream))
            stream, length = stream + step, length - step
        return out

    def write(self, stream, data):
        while data:
            step = min(len(data), self.room - stream % self.room)
            os.pwrite(self.fd, data[:step], self.file_at(stream))
            stream, data = stream + step, data[step:]

    def stream_of(self, file_at):
        for ordinal, (at, size) in self.places.items():
            if at + BLOCK <= file_at < at + size:
                return ordinal * self.room + file_at - at - BLOCK
        return None

    def mend(self, changed):
        """Works out again each checksum virtax keeps of the data bytes `changed`, as the index and the header say."""
        head = bytearray(self.read(0, BLOCK))
        body_len = self.runs * 16 + self.pieces * 4
        body = bytearray(self.read(BLOCK, body_len))
        for piece in sorted({at // PIECE for at in changed}):
            length = min(PIECE, self.data_bytes - piece * PIECE)
            struct.pack_into("<I", body, self.runs * 16 + piece * 4, crc32c(self.read(self.data_at + piece * PIECE, length)))
        self.write(BLOCK, bytes(body))
        struct.pack_into("<I", head, 48, crc32c(body))
        # A sealed layer's table holds tags, which only the key makes: they are left as they are.
        if self.sliced and self.magic == b"VXMM":
            count = -(-self.data_bytes // SLICE)
            table = bytearray(self.read(self.slices_at, count * 4))
            for index in sorted({at // SLICE for at in changed}):
                length = min(SLICE, self.data_bytes - index * SLICE)
                struct.pack_into("<I", table, index * 4, crc32c(self.read(self.data_at + index * SLICE, length)))
            self.write(self.slices_at, bytes(table))
            struct.pack_into("<I", head, 72, crc32c(table))
        struct.pack_into("<I", head, BLOCK - 4, crc32c(head[:BLOCK - 4]))
        self.write(0, bytes(head))


def memory_layers(fd, segments):
    names = {layer for layer, ordinal, _, kind in segments.values() if ordinal == 0}
    layers = {}
    for name in names:
        try:
            layer = Layer(fd, name, segments)
        except (KeyError, StopIteration, struct.error):
            continue
        if layer.magic in (b"VXMM", b"VXME"):
            layers[name] = layer
    return layers


def main():
    pool, what, *rest = sys.argv[1:]
    fd = os.open(pool, os.O_RDWR if what in ("change", "flip", "flip-sealed", "break") else os.O_RDONLY)
    wanted = rest[0].encode() if what in ("find", "change") else None
    segments, found = scan(fd, wanted)
    layers = memory_layers(fd, segments)
    for name, layer in sorted(layers.items()):
        print(f"layer {name}: {'sealed' if layer.magic == b'VXME' else 'open'}, {layer.data_bytes >> 20} MiB")
    if what == "find":
        for at in found:
            owner = next((name for name, layer in layers.items() if layer.stream_of(at) is not None), None)
            print(f"{wanted.decode()!r} at byte {at} of the pool, in {owner or 'no layer of memory'}")
        print(f"found {len(found)} times")
    elif what == "change":
        new = rest[1].encode()
        assert len(new) == len(wanted), "NEW is as long as OLD"
        changed = {}
        for at in found:
            for name, layer in layers.items():
                stream = layer.stream_of(at)
                if stream is not None and layer.magic == b"VXMM" and stream >= layer.data_at:
                    layer.write(stream, new)
                    changed.setdefault(name, set()).update(range(stream - layer.data_at, stream - layer.data_at + len(new)))
        for name, at in changed.items():
            layers[name].mend(at)
            print(f"changed {name} in {len({a // PIECE for a in at})} pieces, and mended its checksums")
        print(f"changed {sum(1 for _ in found)} places")
    elif what in ("flip", "flip-sealed"):
        names = rest[:1] if what == "flip" else [name for name, layer in layers.items() if layer.magic == b"VXME"]
        for name in names:
            layer = layers[name]
            stream = layer.data_at + layer.data_bytes // 2
            byte = layer.read(stream, 1)[0]
            layer.write(stream, bytes([byte ^ 0x10]))
            layer.mend({layer.data_bytes // 2})
            print(f"flipped a bit of byte {layer.data_bytes // 2} of {name}'s data, and mended its checksums")
    elif what == "break":
        # As a disk or a bucket might: a bit changed, and no checksum mended.
        for name, layer in layers.items():
            stream = layer.data_at + layer.data_bytes // 2
            layer.write(stream, bytes([layer.read(stream, 1)[0] ^ 0x10]))
            print(f"broke a bit of byte {layer.data_bytes // 2} of {name}'s data, checksums as they were")
    if what in ("change", "flip", "flip-sealed", "break"):
        os.fsync(fd)


if __name__ == "__main__":
    main()
