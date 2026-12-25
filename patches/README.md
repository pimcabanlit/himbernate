# Our changes to virtax

One file for each commit we make on top of virtax v0.1.20, written by `scripts/upstream export`. `scripts/upstream fetch` gets that release from [boxd-sh/virtax](https://github.com/boxd-sh/virtax) and puts them on it, so everything in these files is ours and everything else in the result is virtax's.

A patch keeps the licence of the code it changes: GPL-2.0-only for the kernel module (`worker/kernel/`), PolyForm Noncommercial 1.0.0 with virtax's Small Company Exception for its core, Apache-2.0 for its SDKs, CLI and APIs.
