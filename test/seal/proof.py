#!/usr/bin/env python3
"""What someone who can read or write the pool gets of a sleeping machine. On the server, as root, after server/way:

    proof.py WAY [break]

With `break`, a bit of the sleeping memory is changed and no checksum mended, as a failing disk might, whatever WAY is.

A Redis machine is given a made-up value, held only in its memory, and sleeps. Then the pool is searched for the
value. Where it is found, it is changed there, and every checksum virtax keeps of it is mended (tamper.py), and the
machine wakes: does it hold what was written into the pool? Where it is not found (sealed), one bit of the sleeping
memory is changed and mended the same way, and the machine is asked to wake.
"""
import os, re, secrets, subprocess, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "wake"))
from virtax import done, forget_files, machine, remove, sh, sleep, vx

way = sys.argv[1]
pool = "/var/lib/virtax/pool.img"
tamper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tamper.py")
value, other = ("HIMB-" + secrets.token_hex(12) for _ in range(2))


def pool_tool(*args):
    out = subprocess.run(["python3", tamper, pool, *args], capture_output=True, text=True, check=True).stdout
    return out


def say(what):
    print(f"{way}: {what}", flush=True)


it = machine("docker.io/library/redis:7", "redis-server", "--save", "", memory="1G")
try:
    sh(it, "until redis-cli ping >/dev/null 2>&1; do sleep 0.2; done")
    sh(it, f"redis-cli SET session:42 {value} >/dev/null")
    say(f"in the pool while it runs: {re.search(r'found (\d+) times', pool_tool('find', value))[1]}")
    say(f"hibernated in {sleep(it):.0f} ms")
    forget_files()
    found = int(re.search(r"found (\d+) times", pool_tool("find", value))[1])
    say(f"in the pool while it sleeps: {found}")
    if sys.argv[2:] == ["break"]:
        print(pool_tool("break").strip(), flush=True)
    elif found:
        print(pool_tool("change", value, other).strip(), flush=True)
    else:
        print(pool_tool("flip-sealed").strip(), flush=True)
    forget_files()
    since = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        woke = subprocess.run(["vx", "machine", "wake", it, "--wait"], capture_output=True, text=True, timeout=150)
        say(f"wake: exit {woke.returncode} {woke.stderr.strip()[:300]}")
    except subprocess.TimeoutExpired:
        say("wake: not awake after 150 s")
    got = subprocess.run(["vx", "machine", "exec", it, "--", "redis-cli", "GET", "session:42"],
                         capture_output=True, text=True, timeout=30)
    held = got.stdout.strip()
    say("the machine holds: " + ("the value it was given" if held == value else
                                 "what was written into the pool" if held == other else
                                 f"no answer ({got.stderr.strip()[:200]})"))
    log = subprocess.run(["journalctl", "-u", "virtax-storage", "-u", "virtax-worker", "--since", since, "--no-pager", "-o", "cat"],
                         capture_output=True, text=True).stdout
    for line in log.splitlines():
        if re.search(r"sealed|does not match its checksum|not what was", line) and not re.search(r"(?i)token|secret|pem|kek|password|cert", line):
            say("log: " + re.sub(r"\x1b\[[0-9;]*m", "", line)[:300])
finally:
    remove(it)
    done()
