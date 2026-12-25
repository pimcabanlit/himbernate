#!/usr/bin/env python3
"""Does a web request wake a big machine in time? Run on the server, as root, with vx set up:

    request.py LABEL [times]

A machine runs a web server whose 2.5 million objects are all in memory, behind a virtax host made with --wakes: a
request that comes while the machine sleeps wakes it, and virtax holds the request for up to 10 seconds. Each time the
machine is put to sleep, the host's file cache is dropped, and one request asks for an object picked at random. It says
what came back and after how long, as curl saw it. Everything is removed at the end.
"""
import json, random, statistics, subprocess, sys, time

from kinds import Node
from virtax import answers, done, forget_files, remove, sleep, tag, vx

label = sys.argv[1]
times = int(sys.argv[2]) if len(sys.argv) > 2 else 6
random.seed(label)
name = f"{tag}.example.com"


def request(n):
    """The status, the milliseconds, and whether the answer is the right one."""
    got = subprocess.run(["curl", "-sk", "--max-time", "60", "--connect-to", f"{name}:443:{address}:443", "-w",
                          "\n%{http_code} %{time_total}", f"https://{name}/{n}"], text=True, capture_output=True)
    body, _, said = got.stdout.rpartition("\n")
    status, took = said.split()
    return int(status), float(took) * 1000, body == f"item {n}"


print("test:", tag, label, flush=True)
node, net, host = Node(), None, None
rows = []
try:
    net = json.loads(vx("network", "create", "--name", tag, "--json").stdout)["id"]
    it = node.make(net)
    host = json.loads(vx("host", "create", name, "--to", f"{it}:8080", "--wakes", "--json").stdout)["id"]
    address = subprocess.run("ip -4 route get 1.1.1.1 | sed -n 's/.* src \\([^ ]*\\).*/\\1/p'", shell=True, text=True,
                             capture_output=True).stdout.strip()
    until = time.monotonic() + 120
    while not (last := request(1))[2]:
        if time.monotonic() > until:
            raise RuntimeError(f"the machine's own web server is not reached: {last}")
        time.sleep(1)
    print("awake, five requests take", [round(request(random.randrange(node.many))[1]) for _ in range(5)], "ms", flush=True)
    for at in range(times):
        sleep(it)
        time.sleep(3)
        forget_files()
        status, took, right = request(random.randrange(node.many))
        rows.append({"way": label, "request": at + 1, "status": status, "ms": round(took), "right": right})
        print(json.dumps(rows[-1]), flush=True)
        # Whatever came of it, the machine wakes: the next sleep is of a whole one.
        answers(it, *node.ask(1))
        time.sleep(20)
except Exception as wrong:
    print(f"stopped: {wrong}"[:1500], flush=True)
finally:
    if host:
        vx("host", "remove", host, check=False)
    done()
    if net:
        vx("network", "remove", net, check=False)
later = [row for row in rows if row["request"] > 1]
if later:
    good = [row["ms"] for row in later if row["right"]]
    print(f"\n{label}: {len(good)} of {len(later)} requests answered right" +
          (f", after {statistics.median(good):.0f} ms ({min(good)}-{max(good)})" if good else ""))
print("DONE")
