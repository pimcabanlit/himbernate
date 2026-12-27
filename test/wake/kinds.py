"""The real programs the tests of a wake run: how to make a machine with each, and what to ask it."""
from virtax import machine, sh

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
    memory = "3G"

    def make(self):
        it = machine("docker.io/library/redis:7", "redis-server", "--save", "", "--enable-debug-command", "yes", memory=self.memory)
        sh(it, f"until redis-cli ping; do sleep 0.2; done; redis-cli debug populate {self.many} key 1000")
        return it

    def ask(self, n):
        return ("redis-cli", "getrange", f"key:{n}", "0", str(len(f"value:{n}") - 1)), f"value:{n}"

    def batch(self, ns):
        return ("for n in " + " ".join(map(str, ns)) + "; do redis-cli getrange key:$n 0 $((5 + ${#n})); done",
                "\n".join(f"value:{n}" for n in ns))



class BigRedis(Redis):
    """Half as much again, about as big as a machine on our server of 8 GB can be beside the worker and storage server.
    With 4 million keys and 5 GiB the server ran out of memory before the first wake (run/big-1)."""
    many = 3_000_000
    memory = "4G"

    def make(self):
        it = super().make()
        used = sh(it, "redis-cli info memory | grep -E '^used_memory(_rss)?:' | tr -d '\\r' | tr '\\n' ' '")
        print("big-redis holds", used, "and the machine", sh(it, "free -m | sed -n 2p"), flush=True)
        return it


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

    def make(self, net=None):
        it = machine("docker.io/library/node:22-alpine", "node", "--max-old-space-size=2300", "-e", NODE, memory="3G", net=net)
        sh(it, "until wget -qO- http://127.0.0.1:8080/1 >/dev/null 2>&1; do sleep 0.5; done")
        return it

    def ask(self, n):
        return ("wget", "-qO-", f"http://127.0.0.1:8080/{n}"), f"item {n}"

    def batch(self, ns):
        return ("for n in " + " ".join(map(str, ns)) + "; do wget -qO- http://127.0.0.1:8080/$n; echo; done",
                "\n".join(f"item {n}" for n in ns))
