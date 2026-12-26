#!/usr/bin/env python3
"""Does a web request wake a big machine in time? Run on the server, as root, with vx set up:

    request.py LABEL [times] [idle]

A machine runs a web server whose 2.5 million objects are all in memory, behind a virtax host made with --wakes: a
request that comes while the machine sleeps wakes it, and virtax holds the request for up to 10 seconds. Each time the
machine is put to sleep, the host's file cache is dropped, and one request asks for an object picked at random. It says
what came back and after how long, as curl saw it. curl runs in a small machine on a network of its own, since the
server can't reach its own hosts and such a machine does as a caller from outside does. Between an answer and
the next sleep the machine is left alone for `idle` seconds, 20 unless said. Everything is removed at the end.
"""
import json, random, statistics, sys, time

from kinds import Node
from virtax import answers, caller, done, forget_files, sleep, tag, vx

label = sys.argv[1]
times = int(sys.argv[2]) if len(sys.argv) > 2 else 6
idle = int(sys.argv[3]) if len(sys.argv) > 3 else 20
random.seed(label)
name = f"{tag}.example.com"


def request(n):
    """The status, the milliseconds, and whether the answer is the right one."""
    got = vx("machine", "exec", client, "--", "curl", "-sk", "--max-time", "60", "-w", "\n%{http_code} %{time_total}",
             f"https://{name}/{n}", check=False)
    body, _, said = got.stdout.rpartition("\n")
    status, took = said.split()
    return int(status), float(took) * 1000, body == f"item {n}"


print("test:", tag, label, flush=True)
node, nets, host = Node(), [], None
rows = []
try:
    nets += [json.loads(vx("network", "create", "--name", f"{tag}-{end}", "--json").stdout)["id"] for end in "ab"]
    client = caller(nets[1], name)
    it = node.make(nets[0])
    host = json.loads(vx("host", "create", name, "--to", f"{it}:8080", "--wakes", "--json").stdout)["id"]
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
        time.sleep(idle)
except Exception as wrong:
    print(f"stopped: {wrong}"[:1500], flush=True)
finally:
    if host:
        vx("host", "remove", host, check=False)
    done()
    for net in nets:
        vx("network", "remove", net, check=False)
later = [row for row in rows if row["request"] > 1]
if later:
    good = [row["ms"] for row in later if row["right"]]
    print(f"\n{label}: {len(good)} of {len(later)} requests answered right" +
          (f", after {statistics.median(good):.0f} ms ({min(good)}-{max(good)})" if good else ""))
print("DONE")
