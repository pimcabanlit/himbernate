# Design: wake first, load the rest behind it

Written on 25 December 2026 from the source of virtax v0.1.20 (`29f53836`). Paths are in virtax's repo. What is marked *to check* has not been tried yet.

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
6. **Later: remember what a wake touched.** The module already keeps a *touched* bit per page. Saved with the sleeping memory, it lets the next wake load those pieces first, before anything faults on them.

Steps 1 to 3, and the module's side of 4, are in `patches/0001`. As built:

- Storage tells the list with `Incoming::expect` and hears what is asked with `Incoming::wanted`. A layer takes pages only from its list, only whole, and never lays over one that is here.
- A page is asked for by the fault that needs it, also by one that may not wait (KVM's asynchronous page fault asks, then tries again).
- Looking first whether a page is still missing, and only then for the page, is what makes a page that arrives in between safe. Keep that order.
- A wait ends with the page, with the death of the task, or with an error: the worker gives the layer up (`Control::give_up`), or nobody has handed it in for 120 seconds (the module's `arriving_seconds`).

## What could go wrong

| Risk | What we do about it |
|---|---|
| Storage stops or a piece is corrupt while the machine runs. It can't go back to waiting. | Bring the layer again. If it can't be, fail the layer, so that every waiting fault ends with an error, and stop the machine with a clear reason. Its sleeping copy in the pool is untouched. |
| The machine is hibernated, captured, forked or moved while a layer is still arriving. | First version: those wait until the layer is whole. |
| A page arrives late and covers something the guest wrote. | It can't by construction: guest writes go to the machine's own top layer, arriving pages to the layer below. A test must show it. |
| Deadlock: loading needs memory or a lock that a waiting fault holds. | No wait under the module's lock or a bucket's lock. Test with memory nearly full. |
| Many faults in a row, each waiting for a 1 MiB read, make the first seconds slow. | Measure. Then load the touched pages first (step 6), and try smaller reads. |
| virtax's health checks see a machine that is slow because it waits. | *To check* in `worker/bin`. |

## Other ways, and why not first

- **The module's file layers.** `importLayer` already reads a layer's pages from a file as they are touched (`Layer.fromFile`), and such a layer is usable at once. A file system served by storage could stand in for that file. It needs little or no change to the module, but `freeze` and `merge` treat file layers differently, and each miss makes a trip through a file system. This is the **fallback** if waiting in the module proves too hard, and a quick way to try the idea.
- **`userfaultfd`**, as the others do. virtax's module backs guest memory itself, so its faults never reach `userfaultfd`.
- **Free memory before sleeping** (drop caches in a guest service). Useful, and simple, but it does nothing for a program that really holds 2 GiB. It can be added on top.
