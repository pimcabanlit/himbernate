#!/usr/bin/env python3
"""What could go wrong while a machine runs on memory that still arrives? Run on the server, as root, with vx set up:

    hard.py many [wakes]    sleeps and wakes in a row, with a program writing all the while
    hard.py copy            a machine captured and copied before its memory is whole
    hard.py storage         the storage server killed before a machine's memory is whole
    hard.py worker          the worker killed before a machine's memory is whole
    hard.py full [wakes]    wakes while the server's memory is nearly full
    hard.py swap BUILD      asleep on our build (a directory from scripts/pack) and awake on virtax as released, and back

Every byte the machine holds is compared with its checksum afterwards. A wrong one ends the test at once.
"""
import json, os, random, subprocess, sys, time

from virtax import (answers, done, forget_files, journal, machine, made_disks, made_machines, remove, sh, sleep, tag,
                    vx, wake)

FILES = 6
MARK = "cd /dev/shm && md5sum [0-9]* >sums"
# Beside the files, a program counts in 64 MiB of its own, one number in each 4 KiB, and says when one is not the last
# it wrote there.
COUNTS = r"""
awk 'BEGIN {
    n = 16384
    for (i = 0; i < n; i++) held[i] = sprintf("%04000d", i)
    for (turn = 1; ; turn++) {
        for (i = 0; i < n; i++) {
            if (substr(held[i], 3981) + 0 != i + (turn - 1) * n) { print "WRONG", turn, i > "/dev/shm/counts"; exit }
            held[i] = sprintf("%04000d", i + turn * n)
        }
        print "turn", turn > "/dev/shm/counts"
        close("/dev/shm/counts")
    }
}'
"""


def filled(memory="1536M", size=128):
    it = machine("docker.io/library/busybox:1.37", "sh", "-c", COUNTS + "\nsleep 86400", memory=memory)
    sh(it, f"mount -o remount,size={size * FILES + 128}m /dev/shm; for i in $(seq 0 {FILES - 1}); do "
           f"dd if=/dev/urandom of=/dev/shm/$i bs=1M count={size} 2>/dev/null; done; {MARK}")
    return it


def check(it, what, files=range(FILES)):
    wanted = "|".join(f"  {name}$" for name in files)
    said = sh(it, f"cd /dev/shm && grep -E '{wanted}' sums | md5sum -c - >/tmp/said 2>&1 && echo right || cat /tmp/said; "
                  # Empty for a moment each time it is written.
                  "c=; until [ -n \"$c\" ]; do c=$(cat counts); done; echo \"$c\"")
    first, _, counts = said.partition("\n")
    if first != "right" or not counts.startswith("turn"):
        raise SystemExit(f"  {what}: WRONG: {said[-600:]}")
    return int(counts.split()[1])


def change(it, seed):
    sh(it, f"dd if=/dev/urandom of=/dev/shm/{seed % FILES} bs=1M count=16 seek={seed * 7 % 112} conv=notrunc 2>/dev/null; {MARK}")


def asleep(it):
    sleep(it)
    forget_files()


def many(wakes):
    it = filled()
    turns, early, took = check(it, "before"), 0, []
    for at in range(1, wakes + 1):
        asleep(it)
        # Sometimes asleep again before its memory is whole.
        if at % 5 == 0:
            vx("machine", "wake", it, "--wait")
            time.sleep(random.random() * 0.4)
            asleep(it)
        if at % 10 == 0:
            woke = wake(it)
            early += woke["early"]
            took.append(round(woke["answered"]))
        else:
            vx("machine", "wake", it, "--wait")
        now = check(it, f"wake {at}", range(FILES) if at % 10 == 0 else [random.randrange(FILES)])
        if now < turns:
            raise SystemExit(f"  wake {at}: WRONG: the count went back from {turns} to {now}")
        turns = now
        change(it, at)
        if at % 10 == 0:
            print(f"  {at} wakes, every byte is right; the program is at turn {turns}; first answers {took}", flush=True)
    print(f"  {early} of the {len(took)} wakes looked at closely started early")


def copy():
    it = filled()
    for round in range(3):
        asleep(it)
        since = time.time()
        vx("machine", "wake", it, "--wait")
        point = json.loads(vx("machine", "capture", it, "--name", f"{tag}-{round}", "--json").stdout)["id"]
        whole = any("the rest of the memory the machine started on is here" in line for line in journal(since))
        vx("point", "wait", point)
        disks = json.loads(vx("point", "get", point, "--json").stdout)["disks"]
        boot = next(disk["disk"] for disk in disks if disk["name"] == "boot")
        disk = json.loads(vx("disk", "copy", boot, "--name", f"{tag}-copy-{round}", "--json").stdout)["id"]
        made_disks.append(disk)
        vx("disk", "wait", disk)
        other = json.loads(vx("machine", "create", disk, "--point", point, "--name", f"{tag}-copy-{round}", "--wait",
                              "--json").stdout)["id"]
        made_machines.append(other)
        answers(other)
        check(other, "the copy")
        check(it, "the machine")
        # What one writes the other does not see.
        change(other, round)
        check(it, "the machine, once its copy wrote")
        asleep(other)
        woke = wake(other)
        check(other, "the copy, woken")
        print(f"  copied {'after its memory was whole' if whole else 'halfway'}: both are right, and the copy after "
              f"its own first wake, answering after {woke['answered']:.0f} ms", flush=True)
        remove(other)
        vx("point", "remove", point)


def killed(unit):
    it = filled()
    for round in range(4):
        asleep(it)
        since = time.time()
        vx("machine", "wake", it, "--wait")
        time.sleep(0.1 * round)
        whole = any("the rest of the memory the machine started on is here" in line for line in journal(since))
        subprocess.run(["systemctl", "kill", "--kill-whom=main", "-s", "KILL", unit], check=True)
        began = time.monotonic()
        answers(it)
        # Memory that has not arrived waits for the storage server, so a read of it waits as long as the server is
        # down, and systemd starts it again later after each kill (virtax's unit: 2 s, growing to 60 s). A read
        # that gets no answer is asked again; a wrong byte still ends the test.
        until = began + 180
        while True:
            try:
                turns = check(it, f"after {unit} was killed")
                break
            except RuntimeError as error:
                if "does not answer" not in str(error) or time.monotonic() > until:
                    raise
                time.sleep(1)
        took = time.monotonic() - began
        shown = subprocess.run(["systemctl", "show", unit, "-p", "ActiveEnterTimestampMonotonic", "-p", "NRestarts"],
                               text=True, capture_output=True).stdout
        values = dict(line.split("=", 1) for line in shown.split())
        back = int(values.get("ActiveEnterTimestampMonotonic", "0")) / 1e6 - began
        again = f"systemd started it again {back:.1f} s after the kill" if back > 0 else "read before systemd started it again"
        change(it, round)
        until = time.monotonic() + 60
        while check(it, "and on") <= turns:
            if time.monotonic() > until:
                raise SystemExit("  the program in the machine no longer goes on")
            time.sleep(0.5)
        print(f"  {unit} killed {'after its memory was whole' if whole else 'halfway'}: every byte is right, "
              f"read {took:.1f} s later, and the machine goes on ({again}, restart "
              f"{values.get('NRestarts', '?')})", flush=True)
        time.sleep(5)


def available():
    said = open("/proc/meminfo").read()
    return int(said.split("MemAvailable:")[1].split()[0]) // 1024


def full(wakes):
    """A program holds what the machine leaves of the server's memory but for a few hundred MiB."""
    it = filled()
    turns = check(it, "before")
    left = []
    for at in range(1, wakes + 1):
        sleep(it)
        forget_files()
        time.sleep(3)
        # The machine needs about 1100 MiB: its files, its program, its kernel.
        size = available() - 1100 - 350
        holds = subprocess.Popen(
            [sys.executable, "-c", "import sys, time; held = b'x' * (int(sys.argv[1]) << 20); print('holds', flush=True); time.sleep(600)",
             str(size)], stdout=subprocess.PIPE, text=True,
            # Should there be too little, the kernel ends this and nothing of virtax's.
            preexec_fn=lambda: open("/proc/self/oom_score_adj", "w").write("1000"))
        try:
            holds.stdout.readline()
            before = available()
            woke = wake(it)
            now = check(it, f"wake {at}")
            left.append(available())
            ended = holds.poll()
        finally:
            # Also when the wake fails: the holder must not keep the server full for the tests after this one.
            holds.kill()
            holds.wait()
        if now < turns:
            raise SystemExit(f"  wake {at}: WRONG: the count went back from {turns} to {now}")
        turns = now
        change(it, at)
        print(f"  wake {at}: {size} MiB held, {before} MiB left before the wake and {left[-1]} after; every byte is right, "
              f"first answer {woke['answered']:.0f} ms{'' if ended is None else '; THE HOLDER WAS ENDED, out of memory'}", flush=True)


def swap(build, rounds=3):
    """A machine sleeps on our build and wakes on virtax as released, and the other way round."""
    it = filled()
    turns = check(it, "before")
    for at in range(1, 2 * rounds + 1):
        sleep(it)
        way = "released" if at % 2 else "learning"
        subprocess.run([os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../server/way"), way, build],
                       check=True, stdout=subprocess.DEVNULL)
        forget_files()
        woke = wake(it)
        now = check(it, f"wake {at}")
        if now < turns:
            raise SystemExit(f"  wake {at}: WRONG: the count went back from {turns} to {now}")
        turns = now
        change(it, at)
        print(f"  wake {at}: on {'virtax as released' if at % 2 else 'our build'}, saved by the other; every byte is right, "
              f"first answer {woke['answered']:.0f} ms", flush=True)


print("test:", tag, " ".join(sys.argv[1:]), flush=True)
random.seed(5)
try:
    what = sys.argv[1]
    if what == "many":
        many(int(sys.argv[2]) if len(sys.argv) > 2 else 100)
    elif what == "full":
        full(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
    elif what == "copy":
        copy()
    elif what == "swap":
        swap(sys.argv[2])
    else:
        killed({"storage": "virtax-storage", "worker": "virtax-worker"}[what])
    print("RIGHT")
finally:
    done()
