# Design: wake first, load the rest behind it

Written on 25 December 2026 from the source of virtax v0.1.20 (`29f53836`); our patches are on v0.1.21 (`defc4b89`) since that evening, and nothing here changed with it. Paths are in virtax's repo. What is marked *to check* has not been tried yet.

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
4. **Storage reads wanted pieces first.** It asks the module which pages are wanted, moves their pieces to the front, and otherwise carries on in the background until the layer is whole.
5. **The worker starts the machine** when each layer is whole or expected, and leaves the rest arriving.
6. **What a wake used first is remembered.** It is kept with the sleeping machine, and the next wake loads it before anything faults on it.

All six are built, in `patches/`. As built, starting early (steps 1 to 5):

- Storage tells the list with `Incoming::expect` and hears what is asked with `Incoming::wanted`. A layer takes pages only from its list, only whole, and never lays over one that is here.
- A page is asked for by the fault that needs it, also by one that may not wait (KVM's asynchronous page fault asks, then tries again).
- Looking first whether a page is still missing, and only then for the page, is what makes a page that arrives in between safe. Keep that order.
- A wait ends with the page, with the death of the task, or with an error: the worker gives the layer up (`Control::give_up`), or nobody has handed it in for 120 seconds (the module's `arriving_seconds`). A layer given up is waited for again as soon as a page of it that was missing arrives. That storage only tries again changes nothing, so until then no machine is started on it.
- Storage brings pieces in order until a machine asks for a page; that page's piece goes next. Only 16 reads are under way at once while machines run on the layer, not 1024, so that a wanted piece waits behind few. *To check* on the server: whether 16 keeps the pool busy.
- The worker asks the module how much of a layer is here (`Control::stands`) while it waits for the bring, and starts the machine as soon as each layer is whole or its list is known. It sees the rest through in the background: a bring that fails is ordered again, and after 60 seconds with nothing new, answered or not, the layer is given up. While a machine still runs on it, it is ordered again every 30 seconds, so a machine that never needed what was missing gets it once the pool can be read again. A worker that starts again looks for layers that miss something and sees those through too. When the storage server starts again, it is sent what is left of each order.
- A machine that sleeps again before its memory is whole saves only what it wrote, as always. The layer goes on arriving, so the next wake finds it part way.
- A machine that moves here still waits for all of its memory. So does every start when `[own] start_early = false` is set, when the module is virtax's own, or when a layer's list of pages is out of order. Those layers are brought exactly as virtax brings them: the order says whether a machine may start early on them, and only then is the list told and are the reads held to 16.
- The storage server also reads and writes the machine's memory, for its disks. Those threads belong to one disk each and wait like the guest does. The pool's completion threads never touch the machine's memory, so the loading a disk's thread waits for can't be stuck behind it.
- Touching a page that will never come is a signal that ends a program. In the machine's own process that is right: it fails, and only it. In the storage server or the worker it would take every machine's disks or control with it. So while a machine's memory may miss something, which the module tells (`is_whole`), the storage server has the kernel fetch each page (`MADV_POPULATE_READ`) before it touches it. That waits like a touch does, but ends with an error, and the disk request fails. A request whose own list of buffers is lost, or the place for its answer, can't even fail: it stays marked as in flight and is tried again every 5 seconds. Until it is answered the machine can't be saved, so putting it to sleep is refused rather than losing the request. A worker that must read a whole region to move it waits until all of it is here, and calls the move off if some was given up.

Learning (step 6):

- The module notes, for each region made over layers, which stretches of 64 KiB were first touched, in order, at most 65,536 of them (`Control::used`).
- When the machine sleeps or is captured, the worker puts that list behind the machine's saved state, joined with what earlier wakes used: this wake's first, older ones behind. It is one more field at the end of the state's message, so a worker without our change skips it, and ours takes it off before the machine's process sees the state. A damaged list is ignored.
- The next wake sends the list with the order to bring. Storage reads what a machine waits for first, then the list, then the rest. A fork starts from its parent's list. A move has none.
- It changes only the order, so a wrong list costs time and never a byte. `[own] learn = false` turns it off.
- Recording a wake and loading that first is known from [REAP](https://arxiv.org/abs/2101.09355) and [FaaSnap](https://www.sysnet.ucsd.edu/~voelker/pubs/faasnap-eurosys22.pdf).

## What could go wrong

| Risk | What we do about it |
|---|---|
| Storage stops or a piece is corrupt while the machine runs. It can't go back to waiting. | Bring the layer again. If it can't be, give the layer up, so that every waiting fault ends with an error and the machine stops where it needs the page, with the reason in the worker's log. Its sleeping copy in the pool is untouched, and other machines go on. |
| The machine is hibernated, captured, forked or moved while a layer is still arriving. | Each needs only the machine's own top layer, or reads through the module, which waits page by page. Tested for sleeping and waking again; the others are *to check* on the server. Layers are not merged until they are whole. |
| A page arrives late and covers something the guest wrote. | It can't by construction: guest writes go to the machine's own top layer, arriving pages to the layer below. A test must show it. |
| Deadlock: loading needs memory or a lock that a waiting fault holds. | No wait under the module's lock or a bucket's lock. Test with memory nearly full. |
| Many faults in a row, each waiting for a 1 MiB read, make the first seconds slow. | Measure, with and without step 6, and try smaller reads. |
| virtax's health checks see a machine that is slow because it waits. | *To check* in `worker/bin`. |

## Other ways, and why not first

- **The module's file layers.** `importLayer` already reads a layer's pages from a file as they are touched (`Layer.fromFile`), and such a layer is usable at once. A file system served by storage could stand in for that file. It needs little or no change to the module, but `freeze` and `merge` treat file layers differently, and each miss makes a trip through a file system. This is the **fallback** if waiting in the module proves too hard, and a quick way to try the idea.
- **`userfaultfd`**, as the others do. virtax's module backs guest memory itself, so its faults never reach `userfaultfd`.
- **Free memory before sleeping** (drop caches in a guest service). Useful, and simple, but it does nothing for a program that really holds 2 GiB. It can be added on top.
