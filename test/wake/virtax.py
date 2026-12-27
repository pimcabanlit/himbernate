"""What the tests of a wake share: machines made with vx on the server, and one sleep and wake of them, timed.

Everything made here is named after the test and removed by done().
"""
import json, re, subprocess, time

tag = f"waketest-{int(time.time())}"
made_machines, made_disks = [], []


def vx(*args, check=True, timeout=600):
    try:
        done = subprocess.run(["vx", *args], text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        # A test that hangs says nothing; one that fails keeps the logs.
        raise RuntimeError(f"vx {' '.join(args)}: no answer in {timeout} s")
    if check and done.returncode:
        raise RuntimeError(f"vx {' '.join(args)}: {done.stdout}{done.stderr}")
    return done


def sh(machine, script):
    return vx("machine", "exec", machine, "--", "sh", "-c", script).stdout.strip()


def machine(image, *command, memory="4G", env=(), net=None):
    name = f"{tag}-{len(made_disks)}"
    disk = json.loads(vx("disk", "from-image", image, "--name", name, "--json").stdout)["id"]
    made_disks.append(disk)
    vx("disk", "wait", disk)
    more = [word for pair in env for word in ("--env", pair)]
    if net:
        more += ["--net", f"eth0={net}"]
    it = json.loads(vx("machine", "create", disk, "--name", name, "--cpus", "2", "--memory", memory, *more,
                       "--json", "--", *command).stdout)["id"]
    made_machines.append(it)
    vx("machine", "wait", it, "running")
    answers(it)
    return it


def caller(net, name):
    """A small machine with curl, to which `name` is this server's own address."""
    address = subprocess.run("ip -4 route get 1.1.1.1 | sed -n 's/.* src \\([^ ]*\\).*/\\1/p'", shell=True, text=True,
                             capture_output=True, check=True).stdout.strip()
    it = machine("docker.io/library/buildpack-deps:stable-curl", "sleep", "infinity", memory="512M", net=net)
    vx("machine", "exec", it, "--", "sh", "-c", f"echo '{address} {name}' >>/etc/hosts")
    return it


def remove(it):
    vx("machine", "stop", it, "--force", check=False)
    vx("machine", "wait", it, "stopped", check=False)
    vx("machine", "remove", it, check=False)


def done():
    for it in made_machines:
        remove(it)
    for disk in made_disks:
        vx("disk", "remove", disk, check=False)


def answers(it, probe=("true",), right=None):
    """Waits until a command in the machine succeeds, and says `right` if it has to."""
    until = time.monotonic() + 120
    while True:
        got = vx("machine", "exec", it, "--", *probe, check=False)
        if got.returncode == 0:
            if right is not None and got.stdout.strip() != right:
                raise RuntimeError(f"a wrong answer: {got.stdout[:200]!r}, not {right[:200]!r}")
            return
        if time.monotonic() > until:
            raise RuntimeError(f"the machine does not answer: {got.stderr}")
        time.sleep(0.02)


def to_ms(word):
    number, unit = re.match(r"([\d.]+)(ns|µs|us|ms|s)", word).groups()
    return float(number) * {"ns": 1e-6, "µs": 1e-3, "us": 1e-3, "ms": 1, "s": 1000}[unit]


def journal(since):
    log = subprocess.run(["journalctl", "-u", "virtax-*", "-o", "cat", "--no-pager", f"--since=@{since:.3f}"],
                         text=True, capture_output=True).stdout
    return re.sub(r"\x1b\[[0-9;]*m", "", log).splitlines()


def sleep(it):
    began = time.monotonic()
    vx("machine", "hibernate", it, "--wait")
    return (time.monotonic() - began) * 1000


def forget_files():
    """What the host remembers of the pool must not make a wake look faster than it is."""
    subprocess.run("sync; echo 3 >/proc/sys/vm/drop_caches", shell=True, check=True)


def wake(it, probe=("true",), right=None, then=None):
    """One wake. In ms: until virtax says it runs, until its first answer, until `then` is answered too, and until all
    its memory is here."""
    waited = time.monotonic() + 60
    while True:
        since, began = time.time(), time.monotonic()
        got = vx("machine", "wake", it, "--wait", check=False)
        running = (time.monotonic() - began) * 1000
        if got.returncode == 0:
            break
        # virtax counts a worker's room now and then: what just went to sleep may still be in the last count.
        if "has room" not in got.stderr or time.monotonic() > waited:
            raise RuntimeError(f"vx machine wake: {got.stdout}{got.stderr}")
        time.sleep(1)
    answers(it, probe, right)
    answered = (time.monotonic() - began) * 1000
    if then is not None:
        answers(it, *then)
    hundred = (time.monotonic() - began) * 1000
    # An early start says so, and says when the rest is here.
    time.sleep(0.5)
    until = time.monotonic() + 120
    while True:
        log = journal(since)
        early = any("the machine starts on memory still on its way" in line for line in log)
        rest = [line for line in log if "the rest of the memory the machine started on is here" in line]
        if not early or rest:
            break
        if time.monotonic() > until:
            raise RuntimeError("the rest of its memory is not here after two minutes")
        time.sleep(0.2)
    brought = [line for line in log if "a layer of memory was brought" in line]
    size = sum(int(found[1]) for line in brought if (found := re.search(r"\bbytes=(\d+)", line)))
    took = max((to_ms(found[1]) for line in brought if (found := re.search(r"\btook=(\S+)", line))), default=0)
    whole = max((float(found[1]) for line in rest if (found := re.search(r"\btook_ms=(\d+)", line))), default=0)
    return {"running": running, "whole": whole or running, "answered": answered, "hundred": hundred, "loading": took, "MiB": size / 2**20, "early": early, "log": log}
