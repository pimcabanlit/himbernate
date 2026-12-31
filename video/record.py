#!/usr/bin/env python3
"""Records the video's scenes on the server, as root, with vx set up: what a terminal showed, and when.

    record.py SCENE WAY      a scene below; WAY is how the server is set (server/way), and goes into the recording

It prints the recording as one line of base64 between two marks, for video/render to play at the speed it had. Nothing
in it is acted: the commands run, and their output is what they said. Only the typing is.
"""
import base64, json, os, pty, random, re, secrets, select, sys, time, zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../test/wake"))
from kinds import Node
from virtax import answers, caller, done, forget_files, journal, machine, sh, sleep, tag, vx

scene, way = sys.argv[1], sys.argv[2]
TAKES = 7
COLUMNS, ROWS = {"request": (54, 19)}.get(scene, (78, 18))
events, began = [], time.monotonic()
TAMPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../test/seal/tamper.py")


def show(text):
    events.append((round(time.monotonic() - began, 3), text))


def mark(name):
    """A moment the video points at."""
    events.append((round(time.monotonic() - began, 3), {"mark": name}))


def say(text):
    show(f"\x1b[38;5;245m# {text}\x1b[0m\r\n")
    time.sleep(0.4)


def run(command, env=(), within=None):
    """Types `command` and runs it in a terminal of its own, on the server or `within` a machine; answers what it
    wrote."""
    show("\x1b[1;32m$\x1b[0m ")
    for letter in command:
        show(letter)
        time.sleep(random.uniform(0.012, 0.035))
    time.sleep(0.25)
    show("\r\n")
    mark("ran")
    child, terminal = pty.fork()
    if child == 0:
        os.environ.update({"COLUMNS": str(COLUMNS), "LINES": str(ROWS), "TERM": "xterm-256color", **dict(env)})
        if within:
            os.execvp("vx", ["vx", "machine", "exec", within, "--", "sh", "-c", command])
        os.execvp("bash", ["bash", "-c", f"stty cols {COLUMNS} rows {ROWS}; {command}"])
    wrote, ended = b"", False
    while True:
        try:
            ready, _, _ = select.select([terminal], [], [], 60)
            # A command may say nothing for longer than a minute (a search of the whole pool): it is waited for.
            if not ready:
                ended = os.waitpid(child, os.WNOHANG)[0] == child
                if ended:
                    break
                continue
            data = os.read(terminal, 65536)
        except OSError:
            data = b""
        if not data:
            break
        wrote += data
        show(data.decode(errors="replace"))
    if not ended:
        os.waitpid(child, 0)
    os.close(terminal)
    mark("over")
    return wrote.decode(errors="replace")


def request():
    """A web request to a machine that sleeps, from a small machine elsewhere."""
    node, name, nets, host = Node(), "shop.example.com", [], None
    ask = "curl -sk https://shop.example.com/%d -w '\\n%%{http_code}, %%{time_total} s\\n'"
    try:
        nets += [json.loads(vx("network", "create", "--name", f"{tag}-{end}", "--json").stdout)["id"] for end in "ab"]
        client = caller(nets[1], name)
        it = node.make(nets[0])
        host = json.loads(vx("host", "create", name, "--to", f"{it}:8080", "--wakes", "--json").stdout)["id"]
        until = time.monotonic() + 120
        while not vx("machine", "exec", client, "--", "sh", "-c", ask % 1, check=False).stdout.startswith("item 1\n"):
            if time.monotonic() > until:
                raise RuntimeError("the machine's own web server is not reached")
            time.sleep(1)
        # What is learned, is learned by now.
        for _ in range(3):
            sleep(it)
            time.sleep(3)
            forget_files()
            vx("machine", "wake", it, "--wait")
            answers(it, *node.ask(random.randrange(node.many)))
            time.sleep(20)
        # One wake may be a lucky or an unlucky one: the video shows the middle one of TAKES.
        takes = []
        for _ in range(TAKES):
            sleep(it)
            time.sleep(3)
            forget_files()
            events.clear()
            globals()["began"] = time.monotonic()
            run("vx machine get $M | head -8", {"M": it})
            time.sleep(1)
            wrote = run(ask % random.randrange(node.many), within=client)
            time.sleep(2)
            mark("end")
            took = re.search(r"200, ([0-9.]+) s", wrote)
            takes.append((float(took[1]) if took else float("inf"), list(events)))
            print(f"request: {wrote.split()}", flush=True)
            time.sleep(25)
        takes.sort(key=lambda take: take[0])
        events[:] = takes[len(takes) // 2][1]
        print("the middle one took", takes[len(takes) // 2][0], "s", flush=True)
    finally:
        if host:
            vx("host", "remove", host, check=False)
        done()
        for net in nets:
            vx("network", "remove", net, check=False)


def killed():
    """The storage server ends while a machine that runs still misses most of its memory."""
    it = machine("docker.io/library/busybox:1.37", "sleep", "86400", memory="1536M")
    sh(it, "mount -o remount,size=1100m /dev/shm; cd /dev/shm; for i in 1 2 3 4; do dd if=/dev/urandom of=file-$i bs=1M "
           "count=192 2>/dev/null; done; md5sum file-* >sums")
    vx("machine", "hibernate", it, "--wait")
    time.sleep(3)
    forget_files()
    events.clear()
    globals()["began"] = time.monotonic()
    since, env = time.time(), {"M": it}
    run("vx machine wake $M --wait; systemctl kill -s KILL virtax-storage", env)
    whole = any("the rest of the memory the machine started on is here" in line for line in journal(since))
    print("killed", "after its memory was whole" if whole else "halfway", flush=True)
    time.sleep(1)
    run("vx machine exec $M -- sh -c 'cd /dev/shm && md5sum -c sums'", env)
    time.sleep(1)
    mark("end")


def sealed():
    """Someone who can reach the pool, against a Redis machine that sleeps: they search the pool for a value the
    machine holds only in memory, change it there with virtax's checksums mended, and the machine is woken."""
    it = machine("docker.io/library/redis:7", "redis-server", "--save", "", memory="1G")
    value, other = ("HIMB-" + secrets.token_hex(6) for _ in range(2))
    sh(it, "until redis-cli ping >/dev/null 2>&1; do sleep 0.2; done")
    sh(it, f"redis-cli SET session:42 {value} >/dev/null")
    vx("machine", "hibernate", it, "--wait")
    time.sleep(3)
    forget_files()
    events.clear()
    globals()["began"] = time.monotonic()
    env = {"M": it, "V": value, "W": other, "T": f"python3 {TAMPER} /var/lib/virtax/pool.img"}
    say("the machine sleeps; its value is held in its memory only")
    run("$T find $V | tail -1", env)
    time.sleep(1)
    if way == "released":
        run("$T change $V $W | tail -1", env)
        time.sleep(0.5)
        forget_files()
        run("vx machine wake $M --wait && vx machine exec $M -- redis-cli GET session:42", env)
    else:
        run("$T flip-sealed | tail -1 | cut -c1-60", env)
        time.sleep(0.5)
        forget_files()
        mark("wake")
        run("timeout 15 vx machine wake $M --wait; journalctl -u virtax-worker --since -20s -o cat"
            " | grep -o 'is not readable: .*sealed' | head -1", env)
    time.sleep(2)
    mark("end")


try:
    {"request": request, "killed": killed, "sealed": sealed}[scene]()
finally:
    done()
recording = {"scene": scene, "way": way, "columns": COLUMNS, "rows": ROWS, "events": events}
print("RECORDING", base64.b64encode(zlib.compress(json.dumps(recording).encode())).decode(), "END")
