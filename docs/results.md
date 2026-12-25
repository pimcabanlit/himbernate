# Results

Every number we quote comes from here. Milliseconds unless it says otherwise.

## Baseline: virtax v0.1.20 as released, 25 December 2026

On our server: Vultr VX1 in Tokyo, 2 CPUs, 8 GB of memory, Ubuntu 26.04, kernel 7.0.0-48. Test machine: 2 CPUs, 4 GiB. Median of 2 to 3 sleeps and wakes, the host's file cache dropped before each wake. Made with `test/wake/measure.py`.

| Machine | Sleep | Wake | First answer | of which loading | Loaded |
|---|---:|---:|---:|---:|---:|
| Nothing in use | 365 | 572 | 748 | 413 | 250 MiB |
| 1 GiB in use | 466 | 2,144 | 2,360 | 2,017 | 1,336 MiB |
| 2 GiB in use | 1,763 | 3,807 | 4,017 | 3,661 | 2,431 MiB |
| Redis with 2 million keys | 1,947 | 2,682 | 2,939 | 2,542 | 2,407 MiB |

The rows with 1 and 2 GiB in use hold a file of random bytes in the machine's file cache: the script meant to keep it in a file system in memory, but each command in a virtax machine has its own mounts.

*Wake* is until virtax says the machine runs, *first answer* until a command in it (for Redis, a read of one key) succeeds. The parts with 3 GiB in use and with cached files did not run: the server had no room for the machine.

## Baseline: virtax v0.1.21 as released, 25 December 2026

The same server, script and machine, after the upgrade; worker `009c5ea5e0be`. Medians of 3 sleeps and wakes, in `run/wake-0.1.21`. This is the baseline to compare with from here on.

| Machine | Sleep | Wake | First answer | of which loading | Loaded |
|---|---:|---:|---:|---:|---:|
| Nothing in use | 338 | 459 | 621 | 341 | 250 MiB |
| 1 GiB in use | 316 | 2,163 | 2,366 | 1,972 | 1,336 MiB |
| Redis with 2 million keys | 427 | 2,991 | 3,281 | 2,866 | 2,409 MiB |

The row with 1 GiB in use is a cached file here too. The single wakes of Redis took 2,675, 2,991 and 3,486 ms, so a difference of a few hundred ms says nothing. With 2 GiB in use the server had no room to wake the machine, and the parts with 3 GiB and with cached files did not run.

## How much memory Redis needs for its first answers

Measured on 25 December 2026 in a cloud container, without virtax: 2 million keys of 1,000 bytes, 2,168 MiB in memory. Pages touched, by clearing `/proc/<pid>/clear_refs` and reading `Referenced`.

| Reads of random keys | Memory touched |
|---:|---:|
| 1 | 4.2 MiB |
| 100 | 5.9 MiB |
| 1,000 | 22.7 MiB |
| 20,000 | 199 MiB |

This counts Redis alone, not the guest's kernel, so a real wake needs somewhat more.

## Safety: what we tried to break, 26 December 2026

On our server, with `test/wake/hard.py`: a machine of 1.5 GiB with 768 MiB of random files in memory, whose checksums are compared, and a program that writes 64 MiB of numbers over and over and checks each one it reads back. Every wake started before the memory was whole where the table says *halfway*. No byte was wrong in any of them. `run/hard-5` is worker `1a48ab1a4b8c`; `run/hard-6` is worker `a60bc77b9b00`, the build the numbers below are from.

| What | Times, in hard-5 and hard-6 |
|---|---:|
| Sleep and wake in a row, every fifth time put to sleep again within 0.4 s of waking | 100 and 20 |
| Captured halfway, copied, and the copy put to sleep and woken | 3 and 3 |
| Storage server killed halfway | 4 and 4 |
| Worker killed halfway | 4 and 4 |

After a kill the files were read and right 23 to 29 s later. Most of that is not ours: systemd waits longer before each restart of a service that was killed often, 11 s the sixth time, and reading 768 MiB for the first time after a wake takes 14 s on this server with virtax as released too.

The 101 tests of the kernel module, 9 of them ours, all pass in a virtual machine with 4 processors on the server (`run/mod-6`).
