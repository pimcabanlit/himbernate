# Himbernate

**Machines that sleep with their memory sealed, and answer requests before all their memory has returned.**

Himbernate extends virtax's hibernation with two capabilities: **memory protection at rest and demand-driven restoration.**

When a machine wakes, it does not have to wait for gigabytes of memory to return from storage. It starts running immediately, retrieves the pages it actually needs, and loads the rest in the background. Meanwhile, its sleeping memory remains encrypted and protected against tampering.

The result: machines answer within about a second of waking, without giving up memory integrity or exposing their sleeping state to anyone who can access the storage pool.

**Demo video (3 minutes):** [youtu.be/40X4ttU1DzQ](https://youtu.be/40X4ttU1DzQ) · **virtax with our ten patches on it:** [pimcabanlit/virtax](https://github.com/pimcabanlit/virtax), branch `himbernate` ([the ten commits](https://github.com/pimcabanlit/virtax/commits/himbernate))

**[Sealed while it sleeps](#sealed-while-it-sleeps)** · **[Wake performance](#awake-before-its-memory-is-back)** · **[Why it is hard](#why-it-is-hard)** · **[How it works](#what-it-does)** · **[Implementation](#how-it-is-built)** · **[How to run it](#how-to-run-it)** · [What is new](#what-is-new-and-what-is-not-ours) · [Results](docs/results.md) · [Design](docs/design.md) · [Patches](patches/)

![virtax: v0.1.22 + 10 patches](docs/badges/virtax.svg) ![memory: sealed, AES-256-GCM](docs/badges/memory.svg) ![first answer: 2.7 to 31 times as soon](docs/badges/first-answer.svg) ![sealing costs: within 2% at 200 MB/s](docs/badges/sealing-costs.svg) ![attack on the pool: found 20 times, sealed 0](docs/badges/attack-on-the-pool.svg) ![wrong bytes: none, in every test](docs/badges/wrong-bytes.svg) ![virtax holiday hackathon: 2026](docs/badges/virtax-holiday-hackathon.svg)

## Sealed while it sleeps

Hibernation saves a machine's memory to a storage pool (a file, a volume or a bucket) so the worker can reclaim its resources. But that memory can contain considerably more than application data: session information, credentials, encryption keys, and other sensitive state.

In virtax as released, sleeping memory remains in the pool exactly as it was in the machine. Its integrity relies on CRC-32C checksums, which anyone who can modify the storage can recalculate.

We tested two straightforward attacks against a Redis machine holding a value that existed only in its memory, on our server on 31 December 2026 (`test/seal/proof.py`):

| Attack against sleeping memory | virtax 0.1.22 | Himbernate, sealed |
|---|---|---|
| Search the storage for the value | **Found 20 times**, in plain text | Found 0 times |
| Change the value and recalculate its checksums | **The machine wakes holding the changed value** | Wake refused: *its index is not as it was sealed* |

Himbernate encrypts sleeping memory with AES-256-GCM. Each 16 KiB chunk has its own authentication tag, under a key drawn for that sleep alone.

When memory returns, each chunk is authenticated before the machine can see it. A storage attacker cannot read the memory, change it, or move valid encrypted chunks to other positions.

The important detail is that **sealing does not require the whole memory image to be decrypted before a machine can wake.** Authentication happens as individual chunks arrive, in the order the machine needs them.

The cryptographic building blocks are deliberately conventional: AES-256-GCM, HKDF and SHA-256, as virtax already uses for its own secrets. The engineering challenge was fitting them into a system that starts running while its memory is still being restored.

### What the protection guarantees

- **Integrity before execution.** The memory index has its own authentication tag, verified before the kernel module hears of a single page. A changed index is refused before the machine starts.
- **Independent authentication.** Every 16 KiB chunk has its own tag. A machine waiting for one page does not have to authenticate a whole 1 MiB region.
- **Protection against relocation and replay.** Each chunk is bound to its position, its layer and the layer's length. Every save draws a new salt, so a save that was cut off and started again never reuses a nonce under the same key.
- **Cluster-derived keys.** With `seal_memory = 1`, each worker derives its memory key from the cluster key virtax's installer already gives every node. No additional secret is handed out.
- **No unsealed substitution.** A worker with a key refuses memory saved unsealed, so nobody can put an unsealed copy in a sealed one's place. A save that was cut off is never continued without its key.
- **Processor and device state too.** The machine's processor and device state is sealed as well, and bound to the files kept beside it.
- **Explicit incompatibility.** virtax as released cannot read a sealed index. It says so, and never treats encrypted bytes as memory.

### Threat model

| Who | Protected? |
|---|---|
| Someone who can read the pool: a storage admin, a copied disk or bucket, a backup | **Yes.** They find no memory, only ciphertext. |
| Someone who can write the pool, and recalculate every checksum | **Yes.** A changed, moved or unsealed chunk, index or state is refused; the machine never runs on it. |
| Someone who can delete or withhold the pool | No. The machine cannot wake, and says why; nothing wrong is handed over. |
| The cluster's operator, or root on a worker | No. There is one key per cluster, held by every worker, not one per tenant. |
| A machine's memory while it runs, and its disks | Not covered. Disks are the guest's to encrypt; running memory is what AMD SEV and Intel TDX are for. |

Sealing costs a wake little. On a pool read at 200 MB/s, a large Redis answered its first request in 932 ms sealed and 918 ms without sealing. On the server's own disk, sealing added 51 ms to Redis's first answer, and the last of its memory arrived 2.6 s later. [Full sealing measurements](docs/results.md#sealed-memory-31-december-2026).

## Awake before its memory is back

virtax as released makes a waking machine wait for all of its saved memory: a wake "takes as long as bringing the memory there from the pool", in the words of [its documentation](https://docs.virtax.dev/).

Himbernate changes that sequence. The machine starts running while memory is still arriving. When it touches a page that has not arrived yet, the kernel module asks storage for that page and waits for it alone. The first request can complete without waiting for the whole memory image.

### First right answer after waking

| Workload | virtax 0.1.22 | Himbernate | As soon as |
|---|---:|---:|---:|
| Redis, 2 million keys | 3,270 ms | **543 ms** | 6.0× |
| PostgreSQL, 10 million rows | 5,075 ms | **1,171 ms** | 4.3× |
| Node, 2.5 million objects | 1,665 ms | **622 ms** | 2.7× |
| Redis, 2 million keys, 200 MB/s pool | 12,872 ms | **785 ms** | 16× |
| PostgreSQL, 10 million rows, 200 MB/s pool | 17,370 ms | **2,678 ms** | 6.5× |
| Redis, 3 million keys, 200 MB/s pool | 19,040 ms | **761 ms** | 25× |
| Redis, 3 million keys, 100 MB/s pool | 37,514 ms | **1,220 ms** | 31× |
| A web request waking a Node machine, 200 MB/s pool | 6,252 ms | **954 ms** | 6.6×, [but 1 of 44 took 6 s, and 1 of 30 took 10 s after a longer idle time](#not-solved-yet) |

Medians of 4 to 44 wakes, with 2.3 to 3.1 GiB of memory in use (1.0 to 1.1 GiB for Node; 3.2 GiB for the larger Redis), on a server with two CPUs, all measured on 27 December 2026. Each row's command is in [the results](docs/results.md), with the cases where it did not help.

## Why it is hard

Starting a virtual machine before its memory has returned is not new. Firecracker, QEMU and Cloud Hypervisor do it with Linux's `userfaultfd`.

virtax manages machine memory differently. Its kernel module backs memory itself, so a machine's page faults never reach `userfaultfd`. The demand-driven restoration therefore had to be built inside virtax's own kernel module, in Zig and C, and the storage engine and worker changed with it.

Several constraints made this hard:

- **A running machine cannot be rolled back.** Once it runs, a failed storage server or a missing page cannot send it back to the start. A missing page is fetched again, or the machine fails loudly with the reason. It is never handed zeros.
- **Memory layers are shared.** virtax keeps memory in layers that a machine's copies share. A layer still arriving must serve the machine and its copies, including when the machine is put back to sleep or copied halfway through.
- **Nothing may wait under a lock.** A processor waiting for storage must not hold anything storage needs. Otherwise one stalled machine could stop the server's other machines.
- **Small reads must stay small.** virtax checks memory in 1 MiB pieces. We added a checksum for each 16 KiB, so a missing page costs one small read, and kept the layout readable by virtax as released.
- **Background loading shares two processors.** The rest of the memory loads while the machine runs, and must give way whenever the machine wants a processor.
- **Encryption must not undo the early wake.** Sealing a whole layer as one would make an early wake wait for all of it. Himbernate seals each 16 KiB, and checks the index before the kernel module hears of a single page.

These constraints meet. A faster wake is only worth having if it stays right through failures, copies, shared memory and an attacker who can write the storage.

## What it does

A machine holding 2.2 GiB might need only about 4 MiB to answer its first request. Yet virtax as released makes it wait for all of it to return from the pool. Himbernate removes that dependency with six mechanisms:

1. **Start at once.** The kernel module knows which pages have not arrived. When the machine touches one, it waits for that page alone, and storage fetches it before anything else.
2. **Learn from earlier wakes.** The module records which pages the machine touches first after waking. That is kept with the sleeping machine and loaded first on its next wake. Copies start with what their parent learned.
3. **Fetch only what is needed.** Each 16 KiB has its own checksum, so a missing page no longer costs reading the 1 MiB around it. virtax as released still reads what we save, and we read what it saved: a machine that slept on one woke on the other, six times, with every byte right.
4. **Load the rest behind.** The remaining memory loads while the machine runs, and steps back whenever the machine wants a processor.
5. **Seal sleeping memory.** With a memory key, the pool holds memory that cannot be read, or changed without the wake being refused. A worker without the key refuses it too. Without a key, memory is kept as virtax keeps it.
6. **Never hand over a wrong byte.** Every check happens before a page becomes visible to the machine. Kill the storage server or the worker halfway, put the machine back to sleep halfway, or copy it halfway: it goes on with the right memory. If a page can never come, the machine fails loudly, and its sleeping copy stays as it was.

### How a wake works

```mermaid
sequenceDiagram
    participant W as Worker
    participant K as Kernel module
    participant S as Storage
    participant M as Machine

    W->>S: Bring the memory, first what it used last time
    S->>K: These pages will come (the list, not the pages)
    W->>M: Run
    S->>K: Pages, in the background
    M->>K: Touches a page that has not arrived
    K->>S: This one, now
    S->>K: The page, its checksum and seal checked
    K->>M: Goes on
    S->>K: The rest, stepping back when the machine wants a processor
```

Restoring memory is no longer a step before running. It goes on behind the machine, led by what the machine actually touches.

[The design document](docs/design.md) explains each part, what can go wrong, and what we do about it.

## How it is built

Ten patches against virtax v0.1.22, in [`patches/`](patches/): about 11,000 new lines, nearly half of them tests.

We built on virtax v0.1.22 and did not move with each release. virtax is now at v0.1.28, which still leaves a sleeping machine's memory in the pool unsealed.

| Patch | Change | Where in virtax |
|---|---|---|
| [1](patches/0001-Let-regions-run-on-a-layer-that-is-still-arriving.patch) | Let memory regions run on a layer that is still arriving | Kernel module (Zig and C) |
| [2](patches/0002-Bring-the-memory-machines-wait-for-first.patch) | Bring the memory machines wait for first | Storage engine (Rust) |
| [3](patches/0003-Start-a-machine-while-its-memory-is-still-on-its-way.patch) | Start a machine while its memory is still on its way | Worker |
| [4](patches/0004-Bring-first-what-a-machine-used-first-when-it-last-w.patch) | Bring first what a machine used first when it last woke | All three |
| [5](patches/0005-Keep-memory-that-does-not-come-from-harming-its-mach.patch) | Keep memory that does not come from harming its machine or others | All three |
| [6](patches/0006-Bring-what-a-machine-waits-for-at-once-and-leave-it-.patch) | Bring what a machine waits for at once, and leave it the processors | Kernel module and storage engine |
| [7](patches/0007-Read-what-a-machine-waits-for-once-and-little-ahead-.patch) | Read what a machine waits for once, and little ahead of it on a slow pool | Storage engine |
| [8](patches/0008-Read-of-a-piece-of-memory-what-a-machine-needs-not-a.patch) | Read only the part of a piece of memory that a machine needs | Storage engine |
| [9](patches/0009-Check-machines-on-arriving-layers-against-a-plain-co.patch) | Check machines on arriving layers against a plain copy, on random schedules | Kernel module's tests (Rust), only a test |
| [10](patches/0010-Seal-memory-in-the-pool-whoever-reads-it-reads-nothi.patch) | Seal memory in the pool, with keys from the cluster key | Storage engine, and virtax's installer |

### Testing and failure resistance

What we did to break it, on a real server:

- 100 sleeps and wakes in a row, with a program writing all the while.
- 9 copies of a machine made halfway through its wake.
- The worker killed halfway 12 times, and the storage server 27 times.
- 15 wakes with the server nearly full.

**No byte was wrong in any of them.**

virtax's own tests pass on our build:

- Its soak test of sleeping and waking, with a slowed disk: 168 random steps, 65 of them starting a machine before its memory was there.
- Its 118 kernel module tests, on the server, and its storage engine and worker tests.

Patch 9 adds a tester of our own. It runs the kernel module on random schedules and compares every byte against a plain copy. It caught one of our own mistakes before any other test did. It also found a lost write that virtax 0.1.22 has without our patches:

| Build | Random schedules | Lost writes |
|---|---:|---:|
| virtax 0.1.22 as released | 43,200 | 1 |
| Himbernate | 28,800 | 2 |

We have not found its cause; [more under Not solved yet](#not-solved-yet). [All of the testing](docs/results.md).

## How to run it

You need a server with `/dev/kvm`, Ubuntu 26.04, and nothing on it you care about. Ours is a Vultr VX1 with 2 CPUs, 8 GB of memory and a 120 GB disk.

### 1. Prepare the server

As root:

```sh
git clone https://github.com/pimcabanlit/himbernate
cd himbernate
bash server/setup.sh
. /root/.virtax-env
```

This installs virtax 0.1.22 and tests it with one small machine.

### 2. Build virtax with the patches

About 20 minutes with four CPUs, on this server or on another Ubuntu computer:

```sh
scripts/cloud-setup
scripts/upstream fetch
scripts/pack /root/himbernate-build
```

### 3. Install the patched build

While no machine is running:

```sh
server/swap ours /root/himbernate-build
```

If it does not come up, virtax's own release is put back. `server/swap release` puts it back by hand.

### 4. See it

Redis with two million keys, put to sleep and woken five times:

```sh
python3 test/wake/programs.py himbernate 5 redis
```

The same command after `server/swap release` measures virtax as released.

### Turn on sealing

With a key file on one server:

```sh
server/way sealed /root/himbernate-build
```

This makes a key of 32 random bytes in `/root/virtax/memory.key` the first time, and names it as `memory_key` in `/etc/virtax/storage.toml`.

A cluster set up with virtax's installer needs no key file:

```toml
[cluster]
seal_memory = 1
```

Every worker gets the same key, drawn from the cluster's own key that every node already holds. No new secret is handed out, and another cluster's pool does not open.

Raising `seal_memory` to `2` changes the key: what sleeps from then on is sealed with the new one, and what slept before still wakes. A key file can hold several keys the same way, one a line, newest first.

A worker with a key refuses machines that slept unsealed. While machines that slept before sealing was turned on are still asleep, set `seal_memory_brings_open = true` under `[cluster]` (in a storage file, `bring_open_memory = true`) to wake them too.

To play the attacker against it:

```sh
python3 test/seal/proof.py sealed
```

It searches the pool for a value held only in memory, changes the pool with the checksums mended, and wakes the machine. Its tool is `test/seal/tamper.py`. `proof.py released` does the same against virtax as released.

### More experiments

| To | Run |
|---|---|
| Compare virtax as released, early start alone, and with learning, in turns | `test/wake/compare /root/himbernate-build redis` |
| Repeat the bigger Redis rows (25× and 31×) | `POOL_SPEED=200M test/wake/compare /root/himbernate-build big-redis 2 4`, and `POOL_SPEED=100M` |
| Try to break it: many wakes, copies, killed servers | `python3 test/wake/hard.py many 100` (or `copy`, `storage`, `worker`, `full`) |
| Go back to virtax as released and forth again, with a sleeping machine | `python3 test/wake/hard.py swap /root/himbernate-build` |
| virtax's own random walk of sleeps, wakes, points and stops, every page checked | `test/soak 20` |
| See a wake without a server: our server's terminal, recorded | `asciinema play video/recordings/request-learning.cast` (and `request-released`, `killed-learning`) |

To turn Himbernate off, or only its learning, in `/etc/virtax/worker.toml`:

```toml
[own]
start_early = false   # off: virtax loads everything first, as always
# learn = false       # early start, without the learning
```

### Not solved yet

A program that wants all of its memory at once gets little from an early start.

When Node's garbage collector runs just as its machine wakes, the answer takes several seconds longer; on virtax as released it then takes as long or longer. On virtax 0.1.21 we met it 7 times in 45 requests on ours, against once in 56 on the release. On 0.1.22 one request in 44 was slow (6 s), and one in 30 (10 s) when the machines were idle for 75 seconds before they slept, against none on the release; we did not check that these were the collector too. [What we know of it](docs/results.md#a-web-request-that-wakes-a-machine).

Our random tester found that virtax 0.1.22 itself, without our patches, now and then loses a write: once in 43,200 schedules. On ours it happened twice in 28,800. It needs what the schedules before it left behind, or a timing, and we have not found its cause. [The details](docs/results.md#random-schedules-against-a-plain-copy).

A wake refused for a changed layer is asked again every 0.2 s until the wake's time runs out, as virtax does with any layer it cannot read. The machine never runs on it.

Not tried: moving a machine to another server while its memory is still arriving (we have one server; a move waits for all of it first), a pool in a bucket, and virtax's `put_away`, which is off unless set.

## What is new, and what is not ours

Everything in this repository was made during the hackathon, by Pim and Claude.

- **virtax** is by [its team at boxd](https://github.com/boxd-sh/virtax). Our changes are the files in [`patches/`](patches/), and nothing else in the result is ours.
- **Running a machine before its memory has arrived** is not our idea: Firecracker, QEMU and Cloud Hypervisor do it, with Linux's `userfaultfd`.
- **Recording what a woken machine touches, and loading that first,** is known from research on Firecracker: [REAP](https://arxiv.org/abs/2101.09355) (2021) and [FaaSnap](https://www.sysnet.ucsd.edu/~voelker/pubs/faasnap-eurosys22.pdf) (2022). We used the ideas, not their code.
- **Encrypting what a sleeping machine leaves behind** is not new elsewhere: AWS Lambda SnapStart encrypts its snapshots, and AMD SEV and Intel TDX keep memory encrypted even while the machine runs. The cipher is AES-256-GCM from RustCrypto, which virtax already uses for its own secrets, with HKDF and SHA-256.
- **The video's narrator** is a computer's voice, from the open model [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad (Apache-2.0).

**What we built is all of it, inside virtax.** The waiting is in virtax's kernel module instead of `userfaultfd`. What was learned goes with the sleeping machine and to its copies. Loading gives way to the machine it is for. And memory is sealed in chunks small enough that a machine woken early checks only what it waits for, so sealing keeps the early wake.

## Licence

Each patch keeps the licence of the code it changes: GPL-2.0-only for the kernel module, PolyForm Noncommercial 1.0.0 with virtax's Small Company Exception for its core, and Apache-2.0 for its SDKs, CLI and APIs. More in [`patches/README.md`](patches/README.md).

Everything else we wrote, the scripts, tests, docs and video, is under the [Apache License 2.0](LICENSE), copyright 2026 team demidemi.
