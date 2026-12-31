# Design: wake first, load the rest behind it

Written on 25 December 2026 from the source of virtax v0.1.20 (`29f53836`); our patches are on v0.1.21 (`defc4b89`) since that evening and on v0.1.22 (`16cf28c7`) since 27 December, and nothing here changed with either. Paths are in virtax's repo.

## The problem

A sleeping (hibernated) virtax machine frees its worker, but its wake waits until every page it had in memory has been read back. In our [baseline](results.md), loading takes up almost all of a wake: a machine using 2 GiB waits 3.7 s of its 3.8 s for memory, and one using almost none wakes in 0.6 s. Most of those pages are not needed for the first answer. Redis holding 2.2 GiB touched 4 MiB of it to answer one read, and 23 MiB to answer a thousand.

virtax says this itself. Its post [It's all my faults](https://virtax.dev/blog/its-all-my-faults/) names starting a machine before its memory has arrived as the thing other hypervisors have and virtax does not. Firecracker, QEMU (post-copy) and Cloud Hypervisor (on-demand restore) do it with Linux's `userfaultfd`. The idea is theirs. What is new here is doing it inside virtax's own memory module and storage, where a layer of memory is shared between forks.

## How a wake works today

1. `make_or_bring` in `worker/bin/src/work.rs` collects the layers of memory the machine sleeps in and calls `bring`, before it makes the machine's regions.
2. `bring_once` has the kernel module make an empty layer for each one missing (`receiveLayer` in `worker/kernel/zig/control.zig`, origin `.received`), then sends the storage server `Order::Bring`.
3. `bring_from` in `worker/storage/src/engine/memory.rs` reads the layer from the pool in order, in pieces of 1 MiB, checks each piece's checksum, and writes it into the module. The layer's index, which says which pages it has, is read first. At the end `finish()` marks the layer whole.
4. Only then does `bring` return. The module holds the same line: `createRegion` refuses a layer that is not whole.
5. The machine runs. A page it touches is found by `virtax_fault` in `worker/kernel/zig/fault.zig`, which walks the layers from the top down.

## What we change

**Let a region be made over a layer that is still arriving, and let a fault on a page that has not arrived wait for that page, and ask for it first.**

1. **The module knows what is still to come.** Before the first page, storage hands the module the layer's list of pages from the index. The layer keeps one bit per page: *expected*. Without this, a page that has not arrived looks the same as one the layer never had, and the guest would read zeros or an older page from the layer below.
2. **A layer can be used once its list is there.** `createRegion` accepts a layer that is whole or *expected*.
3. **A fault on an expected page waits.** It notes the page as wanted, lets go of its locks, sleeps until the page is there or the layer has failed, then retries. The module already waits this way when it must make room (`Away.room`, `kernel.fault.waiting`), so the path through KVM exists.
4. **Storage brings wanted pages at once**, and carries on with the rest behind them until the layer is whole, out of the way of the machine that runs.
5. **The worker starts the machine** when each layer is whole or expected, and leaves the rest arriving.
6. **What a wake used first is remembered.** It is kept with the sleeping machine, and the next wake loads it before anything faults on it.

7. **Of a piece of memory, only what is needed first is read first.** virtax reads and checks a layer in pieces of 1 MiB. A checksum for every 16 KiB lets storage read and check a small part.

All seven are built, in `patches/`. As built, starting early (steps 1 to 5):

- Storage tells the list with `Incoming::expect` and hears what is asked with `Incoming::wanted`. A layer takes pages only from its list, only whole, and never lays over one that is here.
- A page is asked for by the fault that needs it, also by one that may not wait (KVM's asynchronous page fault asks, then tries again).
- Looking first whether a page is still missing, and only then for the page, is what makes a page that arrives in between safe. Keep that order.
- A wait ends with the page, with the death of the task, or with an error: the worker gives the layer up (`Control::give_up`), or nobody has handed it in for 120 seconds (the module's `arriving_seconds`). A layer given up is waited for again as soon as a page of it that was missing arrives. That storage only tries again changes nothing, so until then no machine is started on it.
- What a machine waits for, and what it needs soon, goes ahead of the rest. How is below, under "Bringing it without slowing the machine down".
- The worker asks the module how much of a layer is here (`Control::stands`) while it waits for the bring, and starts the machine as soon as each layer is whole or its list is known. It sees the rest through in the background: a bring that fails is ordered again, and after 60 seconds with nothing new, answered or not, the layer is given up. While a machine still runs on it, it is ordered again every 30 seconds, so a machine that never needed what was missing gets it once the pool can be read again. A worker that starts again looks for layers that miss something and sees those through too. When the storage server starts again, it is sent what is left of each order.
- A machine that sleeps again before its memory is whole saves only what it wrote, as always. The layer goes on arriving, so the next wake finds it part way.
- A machine that moves here still waits for all of its memory. So does every start when `[own] start_early = false` is set, when the module is virtax's own, or when a layer's list of pages is out of order. Those layers are brought exactly as virtax brings them: the order says whether a machine may start early on them, and only then is the list told and does the machine come first.
- The storage server also reads and writes the machine's memory, for its disks. Those threads belong to one disk each and wait like the guest does. The pool's completion threads never touch the machine's memory, so the loading a disk's thread waits for can't be stuck behind it.
- Touching a page that will never come is a signal that ends a program. In the machine's own process that is right: it fails, and only it. In the storage server or the worker it would take every machine's disks or control with it. So while a machine's memory may miss something, which the module tells (`is_whole`), the storage server has the kernel fetch each page (`MADV_POPULATE_READ`) before it touches it. That waits like a touch does, but ends with an error, and the disk request fails. A request whose own list of buffers is lost, or the place for its answer, can't even fail: it stays marked as in flight and is tried again every 5 seconds. Until it is answered the machine can't be saved, so putting it to sleep is refused rather than losing the request. A worker that must read a whole region to move it waits until all of it is here, and calls the move off if some was given up.

Learning (step 6):

- The module notes, for each region made over layers, which stretches of 64 KiB were first touched, in order, at most 65,536 of them (`Control::used`).
- When the machine sleeps or is captured, the worker puts that list behind the machine's saved state, joined with what earlier wakes used: this wake's first, older ones behind. It is one more field at the end of the state's message, so a worker without our change skips it, and ours takes it off before the machine's process sees the state. A damaged list is ignored.
- The next wake sends the list with the order to bring. Storage brings the first 64 MiB of the list as fast as it can, then the rest of the list, then everything else; a page a machine waits for goes past all three. A fork starts from its parent's list. A move has none.
- It changes only the order, so a wrong list costs time and never a byte. `[own] learn = false` turns it off.
- Recording a wake and loading that first is known from [REAP](https://arxiv.org/abs/2101.09355) and [FaaSnap](https://www.sysnet.ucsd.edu/~voelker/pubs/faasnap-eurosys22.pdf).

Bringing it without slowing the machine down:

The first version ran early and learned, and a machine still took long to answer its first hundred requests on the server, though it waited for memory for only a small part of that time. It was standing in line for a processor, behind the loading that was meant to help it. What we found, and what storage does now:

- **A priority does not help.** Storage and the machines are in control groups of their own, and Linux weighs groups against each other first: a priority counts only within one. So each thread that hands in the rest reads how long it stood in line for a processor (`/proc/thread-self/schedstat`). If it did stand in line, someone else wanted that processor, and it stays away for eight times as long, at most 10 ms after each piece. On an idle host it never waits.
- **Half of the host's processors at most** hand in the rest, over all machines that wake at the time, in steps of 64 KiB: the kernel gives a machine's thread the processor at the end of a call, seldom within one.
- **Eight threads each hear one page** that a machine waits for, and read, check and hand in what it asked for themselves, with no queue in between. The first page asked for in a piece brings the 64 KiB around it. All of the piece comes, once, when the machine reads on from there or comes back a fourth time. A layer that can't be read in parts (below) is read a whole piece at a time: then what else was read is kept and handed in later, not read twice.
- **A page that is asked for wakes one of them, and one that is laid wakes only who waits for it.** A fault asks once, and again after a second, in case storage started anew.
- **Reads go past the host's file cache** into buffers the engine has a fixed number of, since copying out of the cache cost more than the reading. If the disk does not allow that, they are read as virtax reads them.
- Between 2 and 16 pieces are read ahead: as many as keep the threads that hand them in busy, and no more than the pool reads side by side. Storage measures that: if twice as many reads at once don't bring at least a quarter more, they only stand in line, and so would a page a machine waits for, behind them. It tries one more again now and then, since a pool may be slow for only a moment.
- The checksum of what was read is checked before any of it is handed in, whichever way it came. The first failure stops the whole bring, and the worker orders it again.

Reading in parts (step 7):

On a disk with the speed of a network volume, the waiting moved from the processors to the disk. A machine that waited for one page waited for 1 MiB. What it used first when it last woke, 64 MiB in stretches of 64 KiB, lay in so many pieces that reading those took several times as long as the 64 MiB would.

- A save writes the checksum of each 16 KiB as well, 4 bytes each, behind the layer's data. The index says where they are and what their own checksum is, in bytes that no virtax so far looks at.
- So **virtax as released reads what we save, and we read what it saved**: without those checksums, or if they are damaged, a layer comes in whole pieces. If the pool has no room for them, the layer is saved without them, and a machine can sleep wherever virtax's own could.
- What a machine used first is read in as few reads as lie close together, at most 16 at once. If it used half of a piece or more, all of the piece is read.
- A pool in a bucket is still read in whole pieces: each read there takes long, however small it is.

### Step 9: seal what sleeps (patch 10)

A sleeping machine's memory lies in the pool as it was in the machine, guarded by CRC-32C, which anyone who can write the pool can work out again. On our server a value held only in a Redis machine's memory was in the pool 16 times as plain text once it slept, and with it changed there and the checksums mended, virtax 0.1.22 woke the machine holding the change ([results](results.md#sealed-memory-31-december-2026)).

- With `memory_key` in a worker's storage settings, a file of 32 bytes, each save of a layer of memory draws a salt of 16 random bytes, and from the key and the salt a key for that layer (HKDF with SHA-256). Each 16 KiB slice is encrypted with AES-256-GCM as it is read from the module, with its place in the layer as its nonce, and the layer's tag, its length and that place as what the tag also covers. A slice moved to another place or another layer does not open.
- The slices' 16-byte tags lie where patch 8 keeps its checksums. The index starts with `VXME`, not `VXMM`, and holds which key (8 bytes of a hash of it, never the key), the salt and a tag of its own over the header and the body: how the pages lie and each piece's checksum. A build without seals finds no layer there, so it can never hand a machine what was sealed as if it were its memory.
- The pieces' CRC-32C stay, of what was sealed: a piece damaged by chance is still caught before anything is opened.
- A bring checks the key and the index's tag before it tells the module of a single page, so a changed layer is refused before any machine runs on it. Then each slice is opened as it is handed in, those a machine waits for first. A slice that does not open fails the bring, as a wrong checksum does (step 5), and nothing of it reaches the module.
- A save that was cut off starts again from its first piece, with a new salt: an earlier try's pieces were sealed with another, and no nonce is ever used with two different slices under one key.
- The machine's processor and device state, kept beside its memory, is sealed the same way as one piece, with a salt of its own; its header starts with `VXSE` instead of `VXSV`. A pin keeps it sealed on the worker's disk too, and opens it as it is read.
- **Where the key comes from.** Every worker must hold the same key, or a machine that slept on one cannot wake on another. virtax's installer already gives every node the cluster's own key (`kek`, which virtax seals its secrets with). With `seal_memory = N` under `[cluster]`, the installer draws memory keys from it with virtax's own `kek::derive` (HKDF with SHA-256, purpose `himbernate memory key N`) and writes them into each worker's `storage.toml`, a root-only file that already holds bucket keys. No new secret travels, and a pool copied to another cluster does not open there.
- **Changing the key.** A worker holds a list of keys, newest first: the newest seals, and a layer opens with the key its index names. Raising `seal_memory` adds a key and keeps the old ones, so nothing that slept before is lost; a key file works the same way, one key a line.
- **No downgrade.** A worker with keys refuses a layer or a state saved open: otherwise whoever writes the pool could put an open index, with checksums anyone can work out, in a sealed one's place. `bring_open_memory` (installer: `seal_memory_brings_open`) lets it bring them, for as long as machines that slept before sealing are still asleep.
- **No resume across a seal.** A sealed save writes a record that says nothing is done, before it seals a byte and at every flush, so a later try, sealed or not, starts again from the first piece and never takes ciphertext for memory.
- **The state is bound to what is beside it.** A state is sealed with a key drawn for states alone (purpose `himbernate sealed state 1`), bound to its header: the point, its length, and the name, length, checksum and SHA-256 of the assets kept beside it. The assets are checked against that sum as they are read, after the state has opened.
- Without a key, layers are saved as before.

## What could go wrong

| Risk | What we do about it |
|---|---|
| Storage stops or a piece is corrupt while the machine runs. It can't go back to waiting. | Bring the layer again. If it can't be, give the layer up, so that every waiting fault ends with an error and the machine stops where it needs the page, with the reason in the worker's log. Its sleeping copy in the pool is untouched, and other machines go on. |
| The machine is hibernated, captured, forked or moved while a layer is still arriving. | Each needs only the machine's own top layer, or reads through the module, which waits page by page. Sleeping, waking and copying a machine halfway are tested on the server ([results](results.md)). Moving one needs a second server, which we don't have, so a move first waits for all of the memory, as virtax does. Layers are not merged until they are whole. |
| A page arrives late and covers something the guest wrote. | It can't by construction: guest writes go to the machine's own top layer, arriving pages to the layer below. A test must show it. |
| Deadlock: loading needs memory or a lock that a waiting fault holds. | No wait under the module's lock or a bucket's lock. Test with memory nearly full. |
| Many faults in a row, each waiting for a 1 MiB read, make the first seconds slow. | Eight are brought at a time, 64 KiB handed in of each, and step 6 brings most before they are asked for. |
| virtax's health checks see a machine that is slow because it waits. | They judge workers, not machines: nothing in `worker/bin` or `worker/vmm` ends a machine for being slow. |

## Other ways, and why not first

- **The module's file layers.** `importLayer` already reads a layer's pages from a file as they are touched (`Layer.fromFile`), and such a layer is usable at once. A file system served by storage could stand in for that file. It needs little or no change to the module, but `freeze` and `merge` treat file layers differently, and each miss makes a trip through a file system. This is the **fallback** if waiting in the module proves too hard, and a quick way to try the idea.
- **`userfaultfd`**, as the others do. virtax's module backs guest memory itself, so its faults never reach `userfaultfd`.
- **Free memory before sleeping** (drop caches in a guest service). Useful, and simple, but it does nothing for a program that really holds 2 GiB. It can be added on top.
