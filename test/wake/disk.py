#!/usr/bin/env python3
"""How the pool's disk answers reads of 1 MiB, as a wake makes them, by how many are under way. On the server, as root."""
import mmap, os, random, threading, time

path, piece, seconds = "/var/lib/virtax/pool.img", 1 << 20, 3
file = os.open(path, os.O_RDONLY | os.O_DIRECT)
# Only parts of the file that hold something: a hole is answered without the disk.
held, at, size = [], 0, os.fstat(file).st_size
while at < size:
    try:
        at = os.lseek(file, at, os.SEEK_DATA)
        end = os.lseek(file, at, os.SEEK_HOLE)
    except OSError:
        break
    held += range((at + piece - 1) // piece, end // piece)
    at = end
print(f"{len(held)} MiB of the pool hold something")
for depth in (1, 2, 3, 4, 6, 8, 16, 32):
    took, until = [], time.monotonic() + seconds

    def read():
        buffer = mmap.mmap(-1, piece)
        while time.monotonic() < until:
            began = time.monotonic()
            os.preadv(file, [buffer], random.choice(held) * piece)
            took.append(time.monotonic() - began)

    threads = [threading.Thread(target=read) for _ in range(depth)]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    took.sort()
    print(f"{depth:3} under way: {len(took) / seconds:5.0f} MiB/s, a read takes {took[len(took) // 2] * 1000:5.1f} ms,"
          f" one in ten over {took[len(took) * 9 // 10] * 1000:5.1f} ms", flush=True)
