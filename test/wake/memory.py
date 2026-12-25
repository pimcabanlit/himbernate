#!/usr/bin/env python3
"""Is a machine's memory right after a wake? Run on the server, as root, with vx set up: memory.py [rounds]

A test machine holds files of random bytes in its memory (/dev/shm: each command has mounts of its own), and their checksums. After each wake they are checked at
once, while the memory still arrives, and written over in part before the next sleep. Then the machine is put to
sleep again before its memory is whole, and checked after that wake too.
"""
import sys, time

from virtax import done, forget_files, journal, machine, sh, sleep, tag, vx, wake

rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
CHECK = "cd /dev/shm && sha256sum -c sums >/tmp/said 2>&1 && echo right || { cat /tmp/said; echo WRONG; }"
MARK = "cd /dev/shm && sha256sum [0-9]* >sums"


def check(it, what, began=None):
    said = sh(it, CHECK)
    took = "" if began is None else f", checked {time.monotonic() - began:.1f} s after the wake began"
    if said != "right":
        raise SystemExit(f"  {what}: {said[-600:]}")
    print(f"  {what}: every byte is right{took}", flush=True)


def change(it, seed):
    # A quarter of one file is written over, so that each round has a new layer on the ones before.
    sh(it, f"dd if=/dev/urandom of=/dev/shm/{seed % 6} bs=1M count=64 seek={seed * 17 % 192} conv=notrunc 2>/dev/null; {MARK}")


print("test:", tag, flush=True)
try:
    it = machine("docker.io/library/busybox:1.37", "sleep", "86400", memory="3G")
    sh(it, f"mount -o remount,size=2g /dev/shm; "
           f"for i in 0 1 2 3 4 5; do dd if=/dev/urandom of=/dev/shm/$i bs=1M count=256 2>/dev/null; done; {MARK}")
    check(it, "before any sleep")
    for round in range(rounds):
        sleep(it)
        forget_files()
        began = time.monotonic()
        vx("machine", "wake", it, "--wait")
        check(it, f"wake {round + 1}", began)
        change(it, round)
    for round in range(rounds):
        sleep(it)
        forget_files()
        since = time.time()
        vx("machine", "wake", it, "--wait")
        time.sleep(0.2 * round)
        whole = any("the rest of the memory the machine started on is here" in line for line in journal(since))
        sleep(it)
        forget_files()
        began = time.monotonic()
        vx("machine", "wake", it, "--wait")
        check(it, f"asleep again {'after its memory was whole' if whole else 'halfway'}, and woken", began)
        change(it, round + rounds)
    woke = (sleep(it), forget_files(), wake(it))[2]
    print(f"  the last wake {'started early' if woke['early'] else 'waited for all its memory'}", flush=True)
    check(it, "last")
    print("RIGHT")
finally:
    done()
