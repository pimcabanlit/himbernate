# Plan

Pim said not to worry about timelines, so this goes for the full version. The riskiest part comes first. Hand-in is by 3 January 06:59 Manila time.

| | Task | Done when | Status |
|---|---|---|---|
| 0.1 | Baseline of a wake | `docs/results.md` has it, made by a script in the repo | Done, 25 Dec |
| 0.2 | Repo and tools | `scripts/check` passes, virtax's worker builds from `upstream/` | Done, 25 Dec |
| 0.3 | The server runs our jobs | a push to `run/hello` prints virtax's version from the server | Needs Pim |
| 1.1 | Our own build of virtax on the server | an unchanged build of v0.1.20 passes the wake test, with a way back to virtax's release | |
| 1.2 | The module takes a layer that is still arriving | a module test reads a page that has not arrived: it waits, gets the right bytes, and never sees zeros | |
| 1.3 | Failure of an arriving layer | module tests: storage goes away, a read fails, the machine is removed; every waiting fault ends | |
| 2.1 | Storage hands over the list first and reads wanted pieces first | storage tests, checksums still checked | |
| 2.2 | The worker starts the machine early | on the server, a 2 GiB machine answers before its memory is whole, and its contents check out afterwards | |
| 2.3 | Sleep, capture, fork and move while arriving | each waits, then works; tested on the server | |
| 3.1 | Measure | the baseline table again, before and after, same script | |
| 3.2 | Remember what a wake touched | the second wake is measured against the first | |
| 3.3 | Hard use | a hundred wakes in a row under load, with memory nearly full, and no wrong page | |
| 4.1 | README and how to run it | someone with a fresh server can follow it | |
| 4.2 | Video, at most 3 minutes | Pim is happy with it | |
| 4.3 | Go public and hand in | the steps in `docs/setup.md`, with Pim's go-ahead | |

If 1.2 is not working by the end of 28 December, switch to the fallback in `docs/design.md`.
