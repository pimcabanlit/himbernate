#!/usr/bin/env python3
"""Records the video's scenes on the server, as root, with vx set up: what a terminal showed, and when.

    record.py SCENE WAY      a scene below; WAY is how the server is set (server/way), and goes into the recording

It prints the recording as one line of base64 between two marks, for video/render to play at the speed it had. Nothing
in it is acted: the commands run, and their output is what they said. Only the typing is.
"""
import base64, json, os, pty, random, select, subprocess, sys, time, zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../test/wake"))
from kinds import Node
from virtax import answers, done, forget_files, journal, machine, sh, sleep, tag, vx

scene, way = sys.argv[1], sys.argv[2]
COLUMNS, ROWS = 78, 22
events, began = [], time.monotonic()


def show(text):
    events.append((round(time.monotonic() - began, 3), text))


def mark(name):
    """A moment the video points at."""
    events.append((round(time.monotonic() - began, 3), {"mark": name}))


def say(text):
    show(f"\x1b[38;5;245m# {text}\x1b[0m\r\n")
    time.sleep(0.4)


def run(command, env=()):
    """Types `command` and runs it in a terminal of its own; answers what it wrote."""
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
        os.execvp("bash", ["bash", "-c", f"stty cols {COLUMNS} rows {ROWS}; {command}"])
    wrote = b""
    while True:
        try:
            ready, _, _ = select.select([terminal], [], [], 60)
            data = os.read(terminal, 65536) if ready else b""
        except OSError:
            data = b""
        if not data:
            break
        wrote += data
        show(data.decode(errors="replace"))
    os.waitpid(child, 0)
    os.close(terminal)
    mark("over")
    return wrote.decode(errors="replace")


def request():
    """A web request to a machine that sleeps."""
    node = Node()
    net = json.loads(vx("network", "create", "--name", tag, "--json").stdout)["id"]
    name, host = "shop.example.com", None
    hosts = open("/etc/hosts").read()
    try:
        it = node.make(net)
        host = json.loads(vx("host", "create", name, "--to", f"{it}:8080", "--wakes", "--json").stdout)["id"]
        address = subprocess.run("ip -4 route get 1.1.1.1 | sed -n 's/.* src \\([^ ]*\\).*/\\1/p'", shell=True, text=True,
                                 capture_output=True).stdout.strip()
        open("/etc/hosts", "w").write(hosts + f"\n{address} {name}\n")
        ask = "curl -sk https://shop.example.com/%d -w '\\n%%{http_code} after %%{time_total} s\\n'"
        until = time.monotonic() + 120
        while subprocess.run(ask % 1, shell=True, text=True, capture_output=True).stdout.split("\n")[0] != "item 1":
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
        sleep(it)
        time.sleep(3)
        forget_files()
        events.clear()
        globals()["began"] = time.monotonic()
        run("vx machine get $M | head -20", {"M": it})
        time.sleep(1)
        mark("asked")
        run(ask % 1234567)
        time.sleep(2)
        log = [line for line in journal(time.time() - 60) if "was brought" in line or "on memory still" in line]
        print("\n".join(log), flush=True)
        time.sleep(15)
    finally:
        open("/etc/hosts", "w").write(hosts)
        if host:
            vx("host", "remove", host, check=False)
        done()
        vx("network", "remove", net, check=False)


try:
    {"request": request}[scene]()
finally:
    done()
recording = {"scene": scene, "way": way, "columns": COLUMNS, "rows": ROWS, "events": events}
print("RECORDING", base64.b64encode(zlib.compress(json.dumps(recording).encode())).decode(), "END")
