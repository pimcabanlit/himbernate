# Himbernate

*Himbing* (Tagalog for deep sleep) + *hibernate*.

Team demidemi's entry for the [virtax holiday hackathon](https://virtax.dev/hackathon/), 21 December 2026 to 2 January 2027.

## What it does

Himbernate lets big virtax machines sleep when they are idle and wake almost at once. Today a waking machine waits until all the memory it had is loaded again. With Himbernate it runs as soon as the memory it needs first is there, and the rest arrives behind it.

This is being built. [How it works](docs/design.md), [what we measured](docs/results.md) and [the plan](docs/build-plan.md).

## How to run it

You need a server that can run [virtax](https://docs.virtax.dev/). [`server/setup.sh`](server/setup.sh) installs virtax 0.1.21 on a fresh Ubuntu 26.04 server and tests it with one small machine. We ran it on a Vultr VX1 server (2 CPUs, 8 GB of memory, 120 GB disk) as its Cloud-Init User Data. More in [docs/setup.md](docs/setup.md).

## What is new

Everything in this repo was made during the hackathon. Our changes to virtax are the files in [`patches/`](patches/), on top of its release v0.1.21; the rest of virtax is by [its team](https://github.com/boxd-sh/virtax), under its own licences. Starting a machine before its memory has arrived is not our idea: Firecracker, QEMU and Cloud Hypervisor do it. Doing it inside virtax is what is new.
