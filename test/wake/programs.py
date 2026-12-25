#!/usr/bin/env python3
"""How soon do real programs answer after a wake? Run on the server, as root, with vx set up:

    programs.py LABEL [wakes] [redis,postgres,node]

Each program gets a machine and its data, all of it in memory. Then it sleeps and wakes again and again, and each
time is asked for something picked at random, whose right answer is known. Times are from asking virtax to wake the
machine: until virtax says it runs, until the first right answer, until 100 more right answers, and until all of its
memory is here. The machines and their disks are removed at the end.
"""
import json, random, statistics, sys, time

from virtax import answers, done, forget_files, machine, remove, sh, sleep, tag, wake

label = sys.argv[1]
wakes = int(sys.argv[2]) if len(sys.argv) > 2 else 8
which = sys.argv[3].split(",") if len(sys.argv) > 3 else ["redis", "postgres", "node"]
random.seed(label)

NODE = """
const items = new Map();
for (let i = 0; i < 2500000; i++) items.set(i, { id: i, name: 'item ' + i, tags: ['a' + i, 'b' + i], at: i * 1.5 });
require('http').createServer((request, answer) => {
  const item = items.get(Number(request.url.slice(1)));
  answer.end(item ? item.name : 'none');
}).listen(8080, () => console.log('ready'));
"""


class Redis:
    many = 2_000_000

    def make(self):
        it = machine("docker.io/library/redis:7", "redis-server", "--save", "", "--enable-debug-command", "yes", memory="3G")
        sh(it, f"until redis-cli ping; do sleep 0.2; done; redis-cli debug populate {self.many} key 1000")
        return it

    def ask(self, n):
        return ("redis-cli", "getrange", f"key:{n}", "0", str(len(f"value:{n}") - 1)), f"value:{n}"

    def batch(self, ns):
        return ("for n in " + " ".join(map(str, ns)) + "; do redis-cli getrange key:$n 0 $((5 + ${#n})); done",
                "\n".join(f"value:{n}" for n in ns))


class Postgres:
    scale = 100
    many = scale * 100_000
    psql = "psql -U postgres -qAt"

    def make(self):
        it = machine("docker.io/library/postgres:17", "docker-entrypoint.sh", "postgres", "-c", "shared_buffers=1600MB",
                     memory="3G", env=("POSTGRES_HOST_AUTH_METHOD=trust",))
        sh(it, "until psql -h 127.0.0.1 -U postgres -c 'select 1' >/dev/null 2>&1; do sleep 0.5; done; "
               f"pgbench -U postgres -i -q -s {self.scale} postgres >/dev/null 2>&1; "
               f"echo 'create extension pg_prewarm; select pg_prewarm($$pgbench_accounts$$); "
               f"select pg_prewarm($$pgbench_accounts_pkey$$); checkpoint;' | {self.psql} >/dev/null")
        return it

    def sql(self, n):
        return f"select bid from pgbench_accounts where aid = {n + 1};"

    def ask(self, n):
        return ("sh", "-c", f'{self.psql} -c "{self.sql(n)}"'), str(n // 100_000 + 1)

    def batch(self, ns):
        return (f'echo "{" ".join(self.sql(n) for n in ns)}" | {self.psql}',
                "\n".join(str(n // 100_000 + 1) for n in ns))


class Node:
    many = 2_500_000

    def make(self):
        it = machine("docker.io/library/node:22-alpine", "node", "--max-old-space-size=2300", "-e", NODE, memory="3G")
        sh(it, "until wget -qO- http://127.0.0.1:8080/1 >/dev/null 2>&1; do sleep 0.5; done")
        return it

    def ask(self, n):
        return ("wget", "-qO-", f"http://127.0.0.1:8080/{n}"), f"item {n}"

    def batch(self, ns):
        return ("for n in " + " ".join(map(str, ns)) + "; do wget -qO- http://127.0.0.1:8080/$n; echo; done",
                "\n".join(f"item {n}" for n in ns))


def ticks():
    """What the server's processors did since it started: how much was taken from it by its host, and all."""
    said = [int(n) for n in open("/proc/stat").readline().split()[1:9]]
    return said[7], sum(said)


def measure(name, program):
    it = program.make()
    answers(it, *program.ask(1))
    print(f"{name}: {sh(it, 'free -m | sed -n 2p')}", flush=True)
    time.sleep(5)
    # What the same answers take of a machine that did not sleep: no wake can be quicker.
    awake = []
    for _ in range(5):
        script, right = program.batch([random.randrange(program.many) for _ in range(100)])
        began = time.monotonic()
        answers(it, ("sh", "-c", script), right)
        awake.append((time.monotonic() - began) * 1000)
    print(f"{name}: 100 answers while awake take {statistics.median(awake):.0f} ms", flush=True)
    rows = []
    for at in range(wakes):
        slept = sleep(it)
        time.sleep(3)
        forget_files()
        command, right = program.ask(random.randrange(program.many))
        script, all_right = program.batch([random.randrange(program.many) for _ in range(100)])
        stolen, all_ticks = ticks()
        woke = wake(it, command, right, then=(("sh", "-c", script), all_right))
        stolen, all_ticks = ticks()[0] - stolen, ticks()[1] - all_ticks
        row = {"way": label, "program": name, "wake": at + 1, "sleep": slept, **{
            key: woke[key] for key in ("running", "answered", "hundred", "whole", "MiB", "early")},
               "stolen": f"{100 * stolen / all_ticks:.0f}%"}
        rows.append(row)
        print(json.dumps({key: rounded(value) for key, value in row.items()}), flush=True)
    remove(it)
    return rows


def rounded(value):
    return round(value) if isinstance(value, float) else value


print("test:", tag, label, flush=True)
found = []
try:
    for name in which:
        try:
            found += measure(name, {"redis": Redis, "postgres": Postgres, "node": Node}[name]())
        except Exception as wrong:
            print(f"{name} stopped: {wrong}"[:1500], flush=True)
finally:
    done()
print(f"\n{label}: medians of wakes 2 and later, ms (least to most)")
for name in dict.fromkeys(row["program"] for row in found):
    later = [row for row in found if row["program"] == name and row["wake"] > 1]
    if later:
        print("  %-9s" % name, "  ".join(
            "%s %.0f (%.0f-%.0f)" % (key, statistics.median(them), min(them), max(them))
            for key in ("sleep", "running", "answered", "hundred", "whole")
            if (them := [row[key] for row in later])))
print("DONE")
