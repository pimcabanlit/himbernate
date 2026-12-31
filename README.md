# Himbernate

**Big virtax machines that sleep sealed, so no one who can reach their storage can read or change their memory, and that answer within a second or so of being woken, not after all their memory is loaded.**

**[Sealed while it sleeps](#sealed-while-it-sleeps)** · **[Wake times](#awake-before-its-memory-is-back)** · **[Why it is hard](#why-it-is-hard)** · **[How it is built](#how-it-is-built)** · **[How to run it](#how-to-run-it)** · [What is new](#what-is-new-and-what-is-not-ours) · [Results](docs/results.md) · [Design](docs/design.md) · [Patches](patches/)

![virtax: v0.1.22 + 10 patches](docs/badges/virtax.svg) ![memory: sealed, AES-256-GCM](docs/badges/memory.svg) ![first answer: 2.7 to 31 times as soon](docs/badges/first-answer.svg) ![sealing costs: within 2% at 200 MB/s](docs/badges/sealing-costs.svg) ![attack on the pool: found 20 times, sealed 0](docs/badges/attack-on-the-pool.svg) ![wrong bytes: none, in every test](docs/badges/wrong-bytes.svg) ![virtax holiday hackathon: 2026](docs/badges/virtax-holiday-hackathon.svg)

*Himbing* (Tagalog for deep sleep) + *hibernate*. Team demidemi's entry for the [virtax holiday hackathon](https://virtax.dev/hackathon/), 21 December 2026 to 2 January 2027.

## Sealed while it sleeps

A sleeping virtax machine leaves all of its memory in the pool (a file, a volume or a bucket) exactly as it was: its keys, its sessions, its data. All that guards it there is a CRC-32C checksum, and anyone can work that out again. We tried both attacks on our server (`test/seal/proof.py`, on 31 December):

| A Redis machine holding a made-up value only in memory, asleep | virtax 0.1.22 | Himbernate, sealed |
|---|---|---|
| Search the storage for the value | **found 20 times**, as plain text | found 0 times |
| Change it there, and fix virtax's checksums as anyone could | **the machine wakes holding the changed value** | the wake is refused: *its index is not as it was sealed* |

With a memory key, Himbernate seals each 16 KiB of a sleeping machine's memory with AES-256-GCM, under a key used for that sleep alone. Each 16 KiB carries a tag that only the key can make. It is checked as it comes back, the parts the machine is waiting for first, so a machine that wakes early still never sees a byte it didn't have. A guest can encrypt its own disks, but only the host can protect its memory while it sleeps. Sealing costs a wake little: from a pool read at 200 MB/s, a big Redis answers first in 932 ms sealed and 918 ms open. From the server's own disk, Redis answers 51 ms later sealed, and the last of its memory arrives 2.6 s later. [How this was measured](docs/results.md#sealed-memory-31-december-2026).

The ciphers are standard on purpose: AES-256-GCM and HKDF, as virtax already uses for its own secrets. What is new is fitting them into a wake that starts before the memory is there:

- **Checked before anything runs.** The layer's index carries a tag of its own, and it is checked before the kernel module hears of a single page. A changed layer is refused before a machine runs on it, not halfway through.
- **Opened in the order it is needed.** Each 16 KiB has its own tag, matching the 16 KiB reads that wake a machine early. A page the machine waits for is opened alone, not the 1 MiB around it.
- **Nothing can be moved or replayed.** Each 16 KiB is bound to its place, its layer and the layer's length. A save that was cut off starts again with a new salt, so a nonce is never used twice under one key.
- **The key is already there.** `seal_memory = 1` draws one key for every worker from the cluster key virtax's installer already gives each node. No new secret is handed out, and raising the number changes the key without losing anything that slept before.
- **No way around it.** A worker with a key brings only what was sealed, so no one can put an unsealed copy in a sealed one's place. A save that was cut off is never continued without its key. The processor and device state is sealed too, bound to the files kept beside it.
- **No silent mix-ups.** virtax as released finds no layer in a sealed index, and says so. It never reads sealed bytes as memory.

## Awake before its memory is back

| First right answer after a wake | virtax 0.1.22 | Himbernate | |
|---|---:|---:|---:|
| Redis, 2 million keys | 3,270 ms | **543 ms** | 6.0 times as soon |
| PostgreSQL, 10 million rows | 5,075 ms | **1,171 ms** | 4.3 times |
| Node, 2.5 million objects | 1,665 ms | **622 ms** | 2.7 times |
| **On a slower disk,** 200 MB a second: Redis | 12,872 ms | **785 ms** | 16 times |
| PostgreSQL | 17,370 ms | **2,678 ms** | 6.5 times |
| **A bigger Redis,** 3 million keys, at 200 MB a second | 19,040 ms | **761 ms** | 25 times |
| The same at 100 MB a second | 37,514 ms | **1,220 ms** | 31 times |
| A web request that wakes a Node machine, also at 200 MB a second | 6,252 ms | **954 ms** | 6.6 times, [but 1 of 44 took 6 s, and 1 of 30 took 10 s after a longer idle time](#not-solved) |

Medians of 4 to 44 wakes, with 2.3 to 3.1 GiB in use (Node 1.0 to 1.1; the bigger Redis says 3.2 GiB), on a server with 2 CPUs, all measured on 27 December 2026. [How this was measured, and what is not better](docs/results.md).

## Why it is hard

Firecracker, QEMU and Cloud Hypervisor run a machine before its memory is back with Linux's `userfaultfd`. That cannot work in virtax: its kernel module backs a machine's memory itself, so a machine's page faults never reach `userfaultfd`. So the waiting had to go into virtax's own module (Zig and C), and every part around it had to change with it.

- **A running machine cannot go back.** Once it runs on memory that is still arriving, a broken pool or a killed storage server can't send it back to the start. A page it lacks is waited for, brought again, or ends the machine loudly with the reason. It is never handed over as zeros.
- **Machines share memory.** virtax keeps a machine's memory in layers that its copies share. A layer still arriving has to serve the machine and every copy made from it, and survive the machine being put back to sleep or copied halfway.
- **Nothing may wait under a lock.** A processor held in the kernel waits for storage, and storage must never need what that processor holds. Otherwise the machine and the server's other machines stop.
- **One page must not cost a megabyte.** virtax checks memory in pieces of 1 MiB. We added a checksum for each 16 KiB so that one missing page costs one small read, and kept the layout readable by virtax as released.
- **Two processors, shared.** The rest of the memory loads while the machine runs, on the same small server, and gives way when the machine wants a processor.
- **Sealing must not undo all that.** AES-GCM over a whole layer would make an early wake wait for all of it. We seal and check each 16 KiB, so a machine woken early checks only what it waits for. The index is checked before the module hears of a single page. A copy saved without the seal is refused, and a cut-off save is never continued without its key. The keys come from the cluster key every node already holds, and can be changed while machines sleep.

## What it does

A virtax machine that sleeps (hibernates) frees its server. But waking it on a worker without its memory "takes as long as bringing the memory there from the pool", in the words of [virtax's documentation](https://docs.virtax.dev/build/hibernate.md): all of it, though a Redis with 2.2 GiB of data touches about 4 MiB to answer one question. The more a machine holds and the slower the storage, the longer it is away.

Himbernate changes virtax itself, so that:

1. **The machine runs at once.** virtax's kernel module knows which pages are still to come. When the machine touches one, it waits for that page alone, and storage fetches it before anything else.
2. **It learns.** The module notes what a machine touches first after a wake. That is kept with the sleeping machine, and the next wake loads it first. A copy of the machine starts with what its parent learned.
3. **It reads only what is needed.** Each 16 KiB of a sleeping machine's memory has a checksum of its own, so a page the machine waits for no longer costs reading the whole 1 MiB around it. virtax as released can still read what we save, and we read what it saved: a machine that slept on one woke on the other, six times, with every byte right.
4. **It stays out of the way.** The rest of the memory loads behind the running machine, and steps back whenever the machine wants a processor.
5. **It sleeps sealed** (with a memory key). Whoever reads the pool reads nothing of a machine's memory, and whoever changes it gets a machine that refuses to wake, never one that wakes with the change. A worker without the key refuses the machine too. Without a key, memory is kept as virtax keeps it.
6. **It never hands over a wrong byte.** Each checksum is checked before the machine can see it. Kill the storage server or the worker halfway, put the machine back to sleep halfway, or copy it halfway: it goes on, with the right memory. If a page can never come, the machine fails loudly, and its sleeping copy stays as it was.

```mermaid
sequenceDiagram
    participant W as Worker
    participant K as Kernel module
    participant S as Storage
    participant M as Machine
    W->>S: bring the memory, first what it used last time
    S->>K: these pages will come (the list, not the pages)
    W->>M: run
    S->>K: pages, in the background
    M->>K: touches a page that is not here
    K->>S: this one, now
    S->>K: the page, its checksum checked
    K->>M: goes on
    S->>K: the rest, stepping back when the machine wants a processor
```

[docs/design.md](docs/design.md) explains each part, what can go wrong, and what we do about it.

## How it is built

Ten patches on virtax v0.1.22, in [`patches/`](patches/): about 11,000 new lines, nearly half of them tests. We built on 0.1.22 and did not move with each release; virtax is at 0.1.28 now, and in 0.1.28 a sleeping machine's memory still lies in the pool unsealed.

| Patch | Where in virtax |
|---|---|
| [1. Let regions run on a layer that is still arriving](patches/0001-Let-regions-run-on-a-layer-that-is-still-arriving.patch) | Kernel module (Zig and C) |
| [2. Bring the memory machines wait for first](patches/0002-Bring-the-memory-machines-wait-for-first.patch) | Storage engine (Rust) |
| [3. Start a machine while its memory is still on its way](patches/0003-Start-a-machine-while-its-memory-is-still-on-its-way.patch) | Worker |
| [4. Bring first what a machine used first when it last woke](patches/0004-Bring-first-what-a-machine-used-first-when-it-last-w.patch) | All three |
| [5. Keep memory that does not come from harming its machine or others](patches/0005-Keep-memory-that-does-not-come-from-harming-its-mach.patch) | All three |
| [6. Bring what a machine waits for at once, and leave it the processors](patches/0006-Bring-what-a-machine-waits-for-at-once-and-leave-it-.patch) | Module and storage engine |
| [7. Read what a machine waits for once, and little ahead of it on a slow pool](patches/0007-Read-what-a-machine-waits-for-once-and-little-ahead-.patch) | Storage engine |
| [8. Read of a piece of memory what a machine needs, not all of it](patches/0008-Read-of-a-piece-of-memory-what-a-machine-needs-not-a.patch) | Storage engine |
| [9. Check machines on arriving layers against a plain copy, on random schedules](patches/0009-Check-machines-on-arriving-layers-against-a-plain-co.patch) | Kernel module's tests (Rust), only a test |
| [10. Seal memory in the pool: whoever reads it reads nothing, whoever writes it changes nothing](patches/0010-Seal-memory-in-the-pool-whoever-reads-it-reads-nothi.patch) | Storage engine, and virtax's installer (`memory_key`) |

What we did to break it, on a real server: 100 sleeps and wakes in a row, a program writing all the while; 9 copies made halfway; the worker killed halfway 12 times, and the storage server 27 times; 15 wakes with the server nearly full. No byte was wrong. **virtax's own soak of sleeping and waking passes** on our build with a slowed disk: 168 random steps, 65 of them starting a machine before its memory was there. virtax's own tests for its module (118 of them, on the server), storage and worker pass too. And patch 9 is a tester of our own that runs the module on random schedules and checks every byte against a plain copy: 28,800 schedules on ours, which also caught a mistake of ours before any other test did, and 43,200 on virtax as released. [All of it](docs/results.md).

## How to run it

You need a server with `/dev/kvm`, Ubuntu 26.04 and nothing on it you care about. Ours is a Vultr VX1 with 2 CPUs, 8 GB of memory and a 120 GB disk.

```sh
# 1. virtax 0.1.22, tested with one small machine. As root.
git clone https://github.com/pimcabanlit/himbernate && cd himbernate
bash server/setup.sh
. /root/.virtax-env

# 2. Build virtax with our patches: 20 minutes with 4 CPUs, on this server or on another Ubuntu computer.
scripts/cloud-setup
scripts/upstream fetch
scripts/pack /root/himbernate-build

# 3. Put it on the server, while no machine runs. If it does not come up, virtax's own release is put back.
server/swap ours /root/himbernate-build

# 4. See it: Redis with 2 million keys, put to sleep and woken 5 times.
python3 test/wake/programs.py himbernate 5 redis
```

`server/way sealed /root/himbernate-build` turns sealing on: it makes a key of 32 random bytes in `/root/virtax/memory.key` the first time, and names it as `memory_key` in `/etc/virtax/storage.toml` A cluster set up with virtax's installer needs no key file: `seal_memory = 1` under `[cluster]` gives every worker the same key, drawn from the cluster's own key that every node already holds, so no new secret is handed out, and another cluster's pool does not open. Raising it to 2 changes the key: what sleeps from then on is sealed with the new one, and what slept before still wakes. A key file can hold several keys the same way, one a line, newest first. A worker with a key refuses machines that slept unsealed: while some that slept before sealing was turned on are still asleep, `seal_memory_brings_open = true` (in a storage file, `bring_open_memory = true`) wakes them too. `python3 test/seal/proof.py sealed` then plays the attacker, and `test/seal/tamper.py` is the attacker's tool. `server/swap release` puts virtax's own release back, and the same `programs.py` measures that. `[own] start_early = false` in `/etc/virtax/worker.toml` turns Himbernate off, `[own] learn = false` only the learning.

| To | Run |
|---|---|
| compare virtax as released, early start alone, and with learning, in turns | `test/wake/compare /root/himbernate-build redis` |
| try to break it: many wakes, copies, killed servers | `python3 test/wake/hard.py many 100` (or `copy`, `storage`, `worker`, `full`) |
| go back to virtax as released and forth again, with a sleeping machine | `python3 test/wake/hard.py swap /root/himbernate-build` |
| virtax's own random walk of sleeps, wakes, points and stops, every page checked | `test/soak 20` |
| see a wake without a server: our server's terminal, recorded | `asciinema play video/recordings/request-learning.cast` (and `request-released`, `killed-learning`) |

### Not solved

A program that wants all of its memory at once gets little from an early start. When Node's garbage collector runs just as its machine wakes, the answer takes several seconds longer; on virtax as released it then takes as long or longer. On virtax 0.1.21 we met it 7 times in 45 requests on ours, against once in 56 on the release. On 0.1.22 one request in 44 was slow (6 s), and one in 30 (10 s) when the machines were idle for 75 seconds before they slept, against none on the release; we did not check that these were the collector too. [What we know of it](docs/results.md#a-web-request-that-wakes-a-machine).

Our random tester found that virtax 0.1.22 itself, without our patches, now and then loses a write: once in 43,200 schedules. On ours it happened twice in 28,800. It needs what the schedules before it left behind, or a timing, and we have not found its cause. [The details](docs/results.md#random-schedules-against-a-plain-copy).

Sealing covers a sleeping machine's memory and its processor and device state, not its disks, which the guest can encrypt itself. There is one key for the whole cluster, not one per tenant, so it protects against whoever reaches the pool, not against the cluster's own operator. A wake refused for a changed layer is asked again every 0.2 s until the wake's time runs out, as virtax does with any layer it cannot read; the machine never runs.

Not tried: moving a machine to another server while its memory is still arriving (we have one server; a move waits for all of it first), a pool in a bucket, and virtax's `put_away`, which is off unless set.

## What is new, and what is not ours

Everything in this repo was made during the hackathon, by Pim and Claude.

- **virtax** is by [its team at boxd](https://github.com/boxd-sh/virtax). Our changes are the files in `patches/`, and nothing else in the result is ours.
- **Running a machine before its memory has arrived** is not our idea: Firecracker, QEMU and Cloud Hypervisor do it, with Linux's `userfaultfd`.
- **Recording what a woken machine touches, and loading that first,** is known from research on Firecracker: [REAP](https://arxiv.org/abs/2101.09355) (2021) and [FaaSnap](https://www.sysnet.ucsd.edu/~voelker/pubs/faasnap-eurosys22.pdf) (2022). We used the ideas, not their code.
- **The video's narrator** is a computer's voice, from the open model [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad (Apache-2.0).
- **Encrypting what a sleeping machine leaves behind** is not new elsewhere: AWS Lambda SnapStart encrypts its snapshots, and AMD SEV and Intel TDX keep memory encrypted even while the machine runs. The cipher is AES-256-GCM from RustCrypto, which virtax already uses to seal its own secrets, with HKDF and SHA-256. What we built is sealing inside virtax's pool, in pieces small enough that a machine woken early checks only what it waits for.
- **What we built is both, inside virtax,** where machines share layers of memory with their copies: the waiting is in virtax's kernel module instead of `userfaultfd`, what was learned goes with the sleeping machine and to its copies, and loading gives way to the machine it is for.

## Licence

Each patch keeps the licence of the code it changes: GPL-2.0-only for the kernel module, PolyForm Noncommercial 1.0.0 with virtax's Small Company Exception for its core, and Apache-2.0 for its SDKs, CLI and APIs. More in [`patches/README.md`](patches/README.md).
