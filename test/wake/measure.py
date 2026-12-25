#!/usr/bin/env python3
"""Where does the time of a virtax wake go? Run on the server, as root, with vx set up.

Makes three test machines, one after the other, and removes them and their disks at the end.
"""
import statistics, subprocess, time

from virtax import done, forget_files, machine, made_machines, remove, sh, sleep, tag, wake

rows = []


def cycle(it, label, probe=("true",)):
    slept = sleep(it)
    time.sleep(3)
    forget_files()
    woke = wake(it, probe)
    rows.append((label, slept, woke["running"], woke["answered"], woke["loading"], woke["MiB"]))
    print("  %-30s sleep %5.0f  wake %5.0f  answers %5.0f  loading %5.0f ms  loaded %5.0f MiB%s"
          % (*rows[-1], "  early" if woke["early"] else ""), flush=True)
    if not woke["MiB"] and len(rows) == 1:
        print("\n".join(line[:300] for line in woke["log"][-12:]), flush=True)


def ramp():
    it = machine("docker.io/library/busybox:1.37", "sleep", "86400")
    sh(it, "mkdir -p /fill; mount -t tmpfs -o size=3300m tmpfs /fill")
    for gib in range(4):
        if gib:
            sh(it, f"dd if=/dev/urandom of=/fill/{gib} bs=1M count=1024 2>/dev/null")
        for _ in range(3):
            cycle(it, f"{gib} GiB in use")
    return it


def cache():
    it = machine("docker.io/library/busybox:1.37", "sleep", "86400")
    free = int(sh(it, "df -m / | tail -1 | awk '{print $(NF-2)}'"))
    size = min(2560, free - 200)
    sh(it, f"dd if=/dev/urandom of=/big bs=1M count={size} 2>/dev/null; sync")
    for _ in range(3):
        sh(it, "cat /big >/dev/null")
        cycle(it, f"{size} MiB of cached files")
    for _ in range(3):
        sh(it, "cat /big >/dev/null; sync; echo 3 >/proc/sys/vm/drop_caches; sleep 8")
        cycle(it, "same, cache dropped first")
    return it


def redis():
    it = machine("docker.io/library/redis:7", "redis-server", "--save", "", "--enable-debug-command", "yes")
    sh(it, "until redis-cli ping; do sleep 0.2; done; redis-cli debug populate 2000000 key 1000")
    for _ in range(3):
        cycle(it, "redis, 2 million keys", ("redis-cli", "get", "key:77"))
    for asks in (1, 1000, 20000):
        got = sh(it, f"""p=$(grep -l '^redis-server$' /proc/[0-9]*/comm | head -1 | cut -d/ -f3)
echo 1 >/proc/$p/clear_refs
awk 'BEGIN {{srand(7); for (i = 0; i < {asks}; i++) print "get key:" int(rand() * 2000000)}}' | redis-cli >/dev/null
awk '/^(Rss|Referenced)/ {{printf "%s %d MiB  ", $1, $2 / 1024}}' /proc/$p/smaps_rollup""")
        print(f"  redis answering {asks} reads: {got}", flush=True)
    return it


print("test:", tag, flush=True)
subprocess.run("uname -r; nproc; free -m | sed -n 2p", shell=True)
try:
    for part in (ramp, cache, redis):
        print(part.__name__, flush=True)
        try:
            remove(part())
        except Exception as wrong:
            print(f"  {part.__name__} stopped: {wrong}", flush=True)
            for it in made_machines:
                remove(it)
finally:
    done()
    print("\nMEDIANS, ms                      sleep  wake  answers  loading  loaded MiB")
    for label in dict.fromkeys(row[0] for row in rows):
        same = [row[1:] for row in rows if row[0] == label]
        print("%-31s %6.0f %5.0f %8.0f %8.0f %11.0f" % (label, *(statistics.median(column) for column in zip(*same))))
    print("DONE")
