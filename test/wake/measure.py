#!/usr/bin/env python3
"""Where does the time of a virtax wake go? Run on the server, as root, with vx set up.

Makes three test machines, one after the other, and removes them and their disks at the end.
"""
import json, re, statistics, subprocess, time

rows, made_machines, made_disks = [], [], []
tag = f"waketest-{int(time.time())}"


def vx(*args, check=True):
    done = subprocess.run(["vx", *args], text=True, capture_output=True)
    if check and done.returncode:
        raise RuntimeError(f"vx {' '.join(args)}: {done.stdout}{done.stderr}")
    return done


def sh(machine, script):
    return vx("machine", "exec", machine, "--", "sh", "-c", script).stdout.strip()


def machine(image, *command):
    name = f"{tag}-{len(made_disks)}"
    disk = json.loads(vx("disk", "from-image", image, "--name", name, "--json").stdout)["id"]
    made_disks.append(disk)
    vx("disk", "wait", disk)
    it = json.loads(vx("machine", "create", disk, "--name", name, "--cpus", "2", "--memory", "4G", "--json", "--", *command).stdout)["id"]
    made_machines.append(it)
    vx("machine", "wait", it, "running")
    answers(it)
    return it


def remove(it):
    vx("machine", "stop", it, "--force", check=False)
    vx("machine", "wait", it, "stopped", check=False)
    vx("machine", "remove", it, check=False)


def answers(it, probe=("true",)):
    until = time.monotonic() + 120
    while (got := vx("machine", "exec", it, "--", *probe, check=False)).returncode:
        if time.monotonic() > until:
            raise RuntimeError(f"the machine does not answer: {got.stderr}")
        time.sleep(0.02)


def to_ms(word):
    number, unit = re.match(r"([\d.]+)(ns|µs|us|ms|s)", word).groups()
    return float(number) * {"ns": 1e-6, "µs": 1e-3, "us": 1e-3, "ms": 1, "s": 1000}[unit]


def cycle(it, label, probe=("true",)):
    began = time.monotonic()
    vx("machine", "hibernate", it, "--wait")
    slept = time.monotonic() - began
    time.sleep(3)
    # What the host remembers of the pool must not make the wake look faster than it is.
    subprocess.run("sync; echo 3 >/proc/sys/vm/drop_caches", shell=True, check=True)
    since, began = time.time(), time.monotonic()
    vx("machine", "wake", it, "--wait")
    running = time.monotonic() - began
    answers(it, probe)
    answered = time.monotonic() - began
    time.sleep(0.5)
    log = subprocess.run(["journalctl", "-u", "virtax-*", "-o", "cat", "--no-pager", f"--since=@{since:.3f}"],
                         text=True, capture_output=True).stdout
    log = re.sub(r"\x1b\[[0-9;]*m", "", log).splitlines()
    brought = [line for line in log if "a layer of memory was brought" in line]
    size = sum(int(found[1]) for line in brought if (found := re.search(r"\bbytes=(\d+)", line)))
    took = max((to_ms(found[1]) for line in brought if (found := re.search(r"\btook=(\S+)", line))), default=0)
    rows.append((label, slept * 1000, running * 1000, answered * 1000, took, size / 2**20))
    print("  %-30s sleep %5.0f  wake %5.0f  answers %5.0f  loading %5.0f ms  loaded %5.0f MiB" % rows[-1], flush=True)
    if not brought and len(rows) == 1:
        print("\n".join(line[:300] for line in log[-12:]), flush=True)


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
subprocess.run("uname -r; nproc; free -m | sed -n 2p; dd if=/var/lib/virtax/pool.img of=/dev/null bs=4M count=256 iflag=direct 2>&1 | tail -1", shell=True)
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
    for it in made_machines:
        remove(it)
    for disk in made_disks:
        vx("disk", "remove", disk, check=False)
    print("\nMEDIANS, ms                      sleep  wake  answers  loading  loaded MiB")
    for label in dict.fromkeys(row[0] for row in rows):
        same = [row[1:] for row in rows if row[0] == label]
        print("%-31s %6.0f %5.0f %8.0f %8.0f %11.0f" % (label, *(statistics.median(column) for column in zip(*same))))
    print("DONE")
