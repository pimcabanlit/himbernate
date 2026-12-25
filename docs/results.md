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

*Wake* is until virtax says the machine runs, *first answer* until a command in it (for Redis, a read of one key) succeeds. The parts with 3 GiB in use and with cached files did not run: the server had no room for the machine.

## How much memory Redis needs for its first answers

Measured on 25 December 2026 in a cloud container, without virtax: 2 million keys of 1,000 bytes, 2,168 MiB in memory. Pages touched, by clearing `/proc/<pid>/clear_refs` and reading `Referenced`.

| Reads of random keys | Memory touched |
|---:|---:|
| 1 | 4.2 MiB |
| 100 | 5.9 MiB |
| 1,000 | 22.7 MiB |
| 20,000 | 199 MiB |

This counts Redis alone, not the guest's kernel, so a real wake needs somewhat more.
