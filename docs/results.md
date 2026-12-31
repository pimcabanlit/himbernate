# Results

Every number we quote comes from here. Milliseconds unless it says otherwise.

## Sealed memory, 31 December 2026

*sealed* is our build with all ten patches (worker `57826e4e7c0a`, module `0.1.22+himbernate.10.40481659`) and a memory key on the server, made there by `server/way sealed` (32 random bytes in `/root/virtax/memory.key`, read by root alone; never shown or copied). *released* is virtax v0.1.22 as it was above.

### What someone who can read or write the pool gets

`test/seal/proof.py`, in `run/proof`. A Redis machine of 1 GiB is given a made-up value of 29 characters, held only in its memory (`--save ""`), and sleeps. `test/seal/tamper.py` then searches the pool for it. Where it finds it, it changes it there to another value of the same length and works out again every checksum virtax keeps of the layer (CRC-32C of each 1 MiB piece, of the index, and of its header), as anyone who can write the pool could. Where it does not, it changes one bit in the middle of the sleeping memory and mends the checksums the same way. Then the machine is woken and asked for the value.

| | released | sealed |
|---|---|---|
| The value in the pool while the machine runs | 0 times | 0 times |
| Hibernated in | 971 ms | 1,066 ms |
| The value in the pool while it sleeps | **16 times**, as plain text | **0 times** |
| What was changed | the value, in 16 places over 8 pieces, checksums mended | one bit, checksums mended |
| The wake | woke | **refused**: *memory layer … in the pool is not readable: its index is not as it was sealed*; not awake after 150 s |
| What the machine holds after it | **the value written into the pool** | nothing: it never ran on the changed memory |

The same again on the twelfth build, the one handed in, with the fixes from the code review (`run/seal16`, worker `ea571bd4bde6`, module `0.1.22+himbernate.10.8562b487`, 31 December): on virtax as released the value was found 0 times while the machine ran and 20 times once it slept (hibernated in 985 ms), changed in 20 places over 9 pieces with the checksums mended, and the machine woke holding the changed value. Sealed, it was found 0 times both ways (hibernated in 1,828 ms, against 974 ms on the eleventh build; one run each, and we did not look into why); one bit flipped with the checksums mended was refused, *its index is not as it was sealed*, and the machine was not awake after 150 s.

Before that, on the eleventh build (`run/seal13`, worker `25a3199bc677`, module `0.1.22+himbernate.10.cd035fe8`, 31 December): on virtax as released the value was found 0 times while the machine ran and 21 times once it slept (hibernated in 1,026 ms), changed in 21 places over 9 pieces with the checksums mended, and the machine woke holding the changed value. Sealed, it was found 0 times both ways (hibernated in 974 ms); one bit flipped with the checksums mended was refused, *its index is not as it was sealed*, and the machine was not awake after 150 s. The value is a new one in each run; we did not look into why it was found 21 times here and 16 in `run/proof`.

The video's recordings of the same attack (`video/recordings/sealed-*.cast`, `run/rec14` and `run/rec15`, eleventh build): on virtax as released the value was found 20 times, changed in 20 places, and the machine woke answering with the changed value; sealed, it was found 0 times, and the wake after a flipped bit was refused (*its index is not as it was sealed*). A search of the whole pool took 86 to 91 s there, which the video shows in a second, saying so.

The first run of the search (`run/plain3`, our nine patches, no key) found the value 0 times while the machine ran and 20 times once it slept. An earlier try (`run/plain2`) used `grep` over the pool's file of 64 GiB, which ran the server out of memory; the server was restarted from Vultr's console, and `tamper.py` reads only where the file holds data, 64 MiB at a time.

The same tool against a pool file in the storage server's tests: on a layer saved open, the changed value comes back in the machine's memory; on a sealed one, it is not found, and a bit changed with its checksums mended is refused. The storage tests of patch 10 check the rest: a bit changed in a slice, two slices swapped, a worker without the key or with another, a sealed layer brought whole and brought while machines run on it, an open layer refused by a worker with a key unless it is told to bring open layers, the same for a state, a save cut off with a key and tried again without one (it starts again, and the memory comes back right), a sealed processor and device state fetched whole with the key and refused without it or changed, and the assets beside a sealed state refused once changed with their checksum mended. These last came from a code review of patch 10.

### A wake that fails leaves a layer in the module, on virtax as released too

After the refused wake in `run/leak11` (eleventh build, sealed) and the machine removed, virtax's kernel module still held one layer of memory, 30 s later too, so `server/swap` could not change the module until the server restarted. To see whose that is, `run/leak12` broke one bit of each layer of memory in the pool with no checksum mended (`proof.py released break`, as a failing disk might) on virtax v0.1.22 as released: its wake was refused for *piece 69 does not match its checksum*, and after the machine was removed the module held one layer just the same. So it is virtax's, not ours: a layer received for a bring that never ends is not given up (the pass that gives layers up looks only at those the cluster lists here). Nothing is lost or wrong, and a restart clears it. We left virtax's behaviour as it is. The broken bits were in layers no machine had any more: the server listed no machines.

### What sealing costs a wake

`run/sealtime`, on the tenth build (worker `57826e4e7c0a`), 31 December. `test/wake/compare` with `WAYS="learning sealed"`: the same build, with learning, without and with a memory key, 10 wakes each, in turns. *Big Redis* is 4 GiB in use from a pool read at 200 MB/s (`POOL_SPEED=200M`); *Redis* is 2 million keys from the pool file at the disk's own speed. Median (fewest to most).

| Program | Way | Hibernated in | Running | First answer | 100 more answers | All memory here |
|---|---|---:|---:|---:|---:|---:|
| Big Redis, 200 MB/s | learning | 767 (562 to 1,135) | 227 (118 to 372) | 918 (738 to 1,084) | 3,084 (2,666 to 3,387) | 18,738 (18,663 to 19,163) |
| | sealed | 723 (544 to 810) | 284 (136 to 645) | 932 (764 to 1,205) | 3,112 (2,373 to 4,559) | 19,162 (18,816 to 20,467) |
| Redis | learning | 606 (481 to 1,067) | 348 (179 to 506) | 751 (618 to 969) | 2,413 (1,972 to 3,220) | 4,858 (3,932 to 6,849) |
| | sealed | 638 (400 to 860) | 332 (269 to 601) | 802 (670 to 1,622) | 2,772 (2,260 to 4,589) | 7,489 (6,426 to 10,938) |

- From a pool at 200 MB/s, sealing is within 2% everywhere: 14 ms on the first answer, 28 on the hundred and first, 0.4 s on all of the memory.
- From the server's own disk, the first answer comes 51 ms (7%) later, the hundred and first 359 ms (15%) later, and all of the memory 2.6 s (54%) later. We think opening the slices on the server's two cores is what takes the time there, as reading does not; we did not measure that alone.
- Hibernating takes as long either way: the ranges overlap.

## On virtax v0.1.22, 27 December 2026

virtax v0.1.22 came out on 27 December, and the server runs it since then (`run/upgrade-0.1.22`). Everything in this section was measured again on it, with our patches moved onto it: *released* is virtax v0.1.22 (worker `14e3906ad7d1`), *early* and *learning* are our build of it with all nine patches (worker `74377a3a7cbb`, module `0.1.22+himbernate.8.25bf05e0`), built as virtax builds its releases (`scripts/pack`). The sections after this one are the tests on v0.1.21 and v0.1.20, kept as they were, and the names in italics point to them.

### Real programs, three ways

The test of *Real programs, three ways* below, unchanged: `test/wake/compare BUILD PROGRAM 2 6` for Redis, PostgreSQL and Node, in `run/time-22`. Each row is the median of 10 wakes (2 machines of 6 wakes, the first of each not counted), and the least and most.

| Program | Way | Running | First right answer | 100 more answers | All memory here |
|---|---|---:|---:|---:|---:|
| Redis, 2 million keys | released | 2,956 (2,740 to 3,879) | 3,270 (3,034 to 4,157) | 4,014 (3,697 to 4,979) | 2,956 |
| | early | 148 (123 to 216) | 636 (565 to 741) | 1,880 (1,800 to 2,044) | 3,036 |
| | learning | 235 (202 to 303) | 543 (517 to 630) | 1,758 (1,623 to 1,844) | 2,914 |
| PostgreSQL, 10 million rows | released | 4,391 (3,721 to 5,393) | 5,075 (4,420 to 6,060) | 5,487 (4,856 to 6,451) | 4,391 |
| | early | 192 (140 to 252) | 1,430 (1,262 to 1,812) | 2,275 (2,028 to 2,739) | 4,437 |
| | learning | 189 (149 to 211) | 1,171 (1,097 to 1,394) | 1,900 (1,720 to 2,043) | 3,644 |
| Node, 2.5 million objects | released | 1,389 (1,163 to 2,262) | 1,665 (1,473 to 2,542) | 2,118 (1,823 to 3,015) | 1,389 |
| | early | 144 (112 to 184) | 642 (607 to 684) | 1,391 (1,361 to 1,483) | 1,817 |
| | learning | 227 (162 to 344) | 622 (543 to 675) | 1,329 (1,164 to 1,425) | 1,755 |

The same hundred answers take a machine that did not sleep 0.47 to 0.52 s for Redis, 0.12 to 0.15 s for PostgreSQL and 0.21 to 0.24 s for Node.

- The first answer comes 6.0 (Redis), 4.3 (PostgreSQL) and 2.7 times (Node) as soon as on virtax v0.1.22 as released, and the hundred and first 2.3, 2.9 and 1.6 times.
- All of the memory is here about as soon as before: 1% sooner for Redis, 17% sooner for PostgreSQL, and 26% later for Node.
- Learning makes the first answer 15% sooner for Redis, 18% for PostgreSQL and 3% for Node.
- Putting a machine to sleep now takes as long as on the release: 455 against 468 ms for Redis, 566 against 580 for PostgreSQL, 412 against 416 for Node.
- virtax as released woke all three faster than on 26 December (Redis's first answer 3,270 against 4,970). The server was slower that day for every way, and the ways take turns so that each row meets the same server.

### On a slower disk

As in *On a slower disk* below: the storage server may read no more than 200 MB a second from its disk. `POOL_SPEED=200M test/wake/compare BUILD PROGRAM 1 5`, in `run/time-22`, each row the median of 4 wakes.

| Program | Way | Running | First right answer | 100 more answers | All memory here |
|---|---|---:|---:|---:|---:|
| Redis, 2 million keys | released | 12,588 (12,463 to 12,734) | 12,872 (12,771 to 12,991) | 13,582 (13,395 to 13,652) | 12,588 |
| | early | 201 (114 to 224) | 958 (895 to 1,065) | 3,350 (3,180 to 3,393) | 12,476 |
| | learning | 167 (143 to 202) | 785 (639 to 895) | 2,913 (2,810 to 3,122) | 12,512 |
| PostgreSQL, 10 million rows | released | 16,688 (16,487 to 17,051) | 17,370 (17,237 to 17,719) | 17,792 (17,658 to 18,118) | 16,688 |
| | early | 184 (114 to 193) | 2,988 (2,295 to 3,175) | 4,670 (3,969 to 5,177) | 16,711 |
| | learning | 138 (118 to 187) | 2,678 (2,390 to 2,769) | 4,020 (3,916 to 4,103) | 16,796 |

- The first answer comes 16 (Redis) and 6.5 times (PostgreSQL) as soon as on virtax as released, and the hundred and first 4.7 and 4.4 times.
- All of the memory is here as soon as before, within 1% either way.
- Learning makes the first answer 18% (Redis) and 10% (PostgreSQL) sooner, and the hundred and first 13% and 14%.

### A bigger machine

The more a machine holds, the longer virtax as released takes to wake it, while the first answer on ours needs about as much as before. So the same test with a Redis of 3 million keys of 1,000 bytes (`big-redis` in `test/wake/kinds.py`, a machine of 4 GiB; Redis says it uses 3,123 MiB, 3,234 MiB resident), about as big as a machine can be on our server of 8 GB beside the worker and the storage server. `POOL_SPEED=200M` and `100M test/wake/compare BUILD big-redis 2 4`, in `run/big-2` and `run/big-3`; each row is the median of 6 wakes (2 machines of 4 wakes, the first of each not counted). Every answer was right.

| Pool | Way | Running | First right answer | 100 more answers | All memory here |
|---|---|---:|---:|---:|---:|
| 200 MB/s | released | 18,689 (18,566 to 18,785) | 19,040 (18,905 to 19,109) | 19,713 (19,510 to 19,819) | 18,689 |
| | early | 194 (95 to 239) | 1,122 (1,067 to 1,196) | 3,726 (3,579 to 3,777) | 18,582 |
| | learning | 124 (90 to 183) | 761 (653 to 855) | 3,067 (2,887 to 3,176) | 18,620 |
| 100 MB/s | released | 37,206 (36,904 to 37,467) | 37,514 (37,220 to 37,761) | 38,126 (37,820 to 38,813) | 37,206 |
| | early | 135 (120 to 158) | 2,456 (2,078 to 3,145) | 8,028 (7,482 to 8,442) | 37,225 |
| | learning | 122 (98 to 157) | 1,220 (1,175 to 1,461) | 6,478 (5,862 to 6,976) | 37,314 |

The same hundred answers take a machine that did not sleep 0.45 to 0.61 s.

- The first answer comes 25 times as soon as on virtax v0.1.22 as released at 200 MB/s, and 31 times at 100 MB/s; the hundred and first 6.4 and 5.9 times.
- Learning makes the first answer 32% sooner at 200 MB/s and 50% at 100 MB/s.
- All of the memory is here as soon as before, within 1%.
- A first try with 4 million keys in a machine of 5 GiB (`run/big-1`) ran the server out of memory before the first wake, and it had to be restarted.

### A web request that wakes a machine

The test of *A web request that wakes a machine* below, unchanged: the Node machine sleeps behind virtax's waking host with the pool at 200 MB/s, and a small machine on another network asks for one object over HTTPS. `test/wake/request.py LABEL 45` and, left idle for 75 seconds before each sleep, `test/wake/request.py LABEL 31 75`; released in `run/request-22-released`, learning in `run/request-22`. The first request of each machine is not counted, as below. Every answer was right.

| Way | Idle before each sleep | Requests | Median (least to most) | Mean | Slow ones |
|---|---|---:|---:|---:|---|
| released | as the test leaves it | 44 | 6,252 (5,768 to 7,653) | 6,300 | none |
| learning | as the test leaves it | 44 | 954 (650 to 6,045) | 1,154 | one, 6.0 s |
| released | 75 s | 30 | 6,176 (5,774 to 7,142) | 6,289 | none |
| learning | 75 s | 30 | 892 (853 to 10,093) | 1,345 | one, 10.1 s |

- The median answer comes 6.6 times as soon as on virtax v0.1.22 as released, and 6.9 times after 75 idle seconds.
- Fewer were slow than on v0.1.21: 1 of 44 against 7 of 45. But after 75 idle seconds one of 30 was slow too, where on v0.1.21 none was, so idling longer is not shown to help here. We did not log what Node did in these runs; the slow ones look like the garbage collector of *Why some take so long* below, which we have not shown.
- virtax as released answers about as on 26 December (6,252 against 6,170 ms), and none of its answers was slow.
- The video's recordings (`video/record.py`, `run/film-4`) are the middle one of 7 requests each, the same way: 1,359 ms (695 to 1,594) on ours with learning, and 6,646 (5,773 to 6,986) on virtax as released.

### Safety

The tests of *Safety* below, on the same builds, in `run/safe-1`, `run/safe-2`, `run/storage-why`, `run/storage-why-2` and `run/safe-3`. No byte was wrong in any of them.

| What | Times | |
|---|---:|---|
| Sleep and wake in a row, every fifth time put to sleep again within 0.4 s of waking | 100 | first answers 575 to 898 ms; all 10 looked at closely started early |
| Captured halfway, copied, and the copy put to sleep and woken | 9 | the copy's first answer 649 to 914 ms |
| Worker killed halfway | 12 | read again 26 to 83 s later, longer as systemd's delay grows (below) |
| Storage server killed halfway, on ours | 27 | 22 read again 24 to 82 s later; 5 times the test as it was gave up before the server was back (below) |
| Storage server killed halfway, on virtax as released | 24 | 23 read again 20 s later; once it hung (below) |
| With the server nearly full | 15 | machines holding 4.4 to 4.7 GiB of random files, 1.5 GiB free before each wake and 395 to 2,160 MiB after it; first answer 475 to 1,120 ms |
| Back to virtax as released and forth (`hard.py swap`) | 6 | first answer 2.8 to 3.5 s on the release, 0.5 to 0.8 s on ours |

**When the storage server is killed.** A machine whose memory is still arriving waits for it, and that memory comes from the storage server, so a machine on ours waits for as long as that server is down: its files were read again about 22 s after systemd had started the server again. On virtax as released all of the memory is here before the machine runs, and the files were read again 20 s after each kill, the server back or not. How long the server stays down is virtax's own setting: its unit starts it again 2 s after a kill, growing to 60 s after ten kills that close together. So on ours the reads took 24 s after the first kill of a row and 82 s after the eleventh. In `run/safe-1` and `run/storage-why` the test gave up on its own read 5 times, each time before the server was back and with nothing read wrong (*the machine's worker, or init in the machine, does not answer*). The test asks again now, for up to 180 s, and `server/way` starts every build from systemd's shortest delay: in `run/storage-why-2`, 12 kills on each build, all right.

**virtax as released once hung.** In `run/storage-why`, the twelfth kill of a row on virtax v0.1.22 as released (so started again 60 s later) left its machine without its disk: the worker said *its storage server has not said what it writes … to on this link within 10 s: the machine runs on here, untouched* every 130 s for two hours, until the job was stopped at its 3-hour limit. It did not happen again in the 12 kills of `run/storage-why-2`. It is virtax's own, and we have not looked into it.

**virtax's own soak** (`test/soak 25 1`, storage at 200 MB/s, `run/safe-3`): PASS, 168 steps in 25 minutes, no failure, no refusal, no page wrong; 65 times a machine ran before all of its memory was there.

The 118 tests of the kernel module on v0.1.22, ours among them, all pass in a virtual machine with 4 processors on the server (`run/safe-2`).

### Random schedules against a plain copy

A test of our own for the kernel module, `random_schedules_read_what_a_plain_copy_holds` (patch 9, `worker/kernel/tests/memory/schedules.rs`). A seed makes a stack of layers, some still arriving, some files, and machines over them; their threads read and write through the mapping, the kernel and the module's own read, while storage brings pages in no order and now and then twice, layers are frozen, merged, given up and handed in anew, machines forked and pages given back and put away. The test keeps what every page must hold in its own memory and compares every byte read with it. It runs in an emulated machine with 4 processors in a cloud container (`test/module/in-emulated-vm random_schedules`), with our patches 1 to 8 as on `claude/virtax-0.1.22` at `5111e9f`.

| Run | Time | Writes | Accesses that waited | Late | Freezes | Merges | Forks | Given up |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 400 schedules from seed 1, pages put away in every third batch | 119 s | 55,384 | 6,831 | 0 | 2,784 | 661 | 276 | 202 |
| The same, no pages put away (`VIRTAX_TRY_WITHOUT=put-away`) | 103 s | 55,385 | 6,946 | 0 | 2,784 | 678 | 276 | 205 |
| Seed 7, 8 times | 2 s | 496 | 176 | 0 | 40 | 0 | 0 | 0 |

Every schedule passed. Besides every byte, the test fails when a page that was waited for came more than 2 s later without storage ever having been asked for it, and when more than 1 in 100 of the accesses that waited are *late*: they ended more than 0.75 s after the last page they waited for was laid, which is a fault that went on only when it looked again by itself, after a second.

**Long runs.** Then batches of 1,600 schedules, one after another, from seed 1001 in steps of 1,600, with no pages put away, on our module and on virtax v0.1.22 without our patches (no layer arriving), one after the other in the same container:

| Run | Batches run | Passed | Writes in the batches that passed | Accesses that waited, in those | Late | Lost a write |
|---|---:|---:|---:|---:|---:|---|
| Our module, seeds 1001 to 29800, 2 hours | 18 | 16 | 3,490,250 | 445,429 | 0 | Seed 11339: page 3 of machine 2, read by the kernel. Seed 13159: page 114 of machine 3, read through the mapping. Each write 1 of thread 0 |
| virtax v0.1.22, seeds 1001 to 45800, 1 h 55 min | 27 | 26 | 5,659,554 | none, no layer arrives | 0 | Seed 34997: page 100 of machine 1, write 1 of thread 1, the same through the mapping and the kernel |

One batch of virtax's, from seed 20201, did not run: the emulated machine's own kernel panicked while it started its disk, before the module was loaded. Neither of our two failing seeds fails alone, 40 times each, on our module or on virtax's, so the lost write needs what the schedules before it left behind, or a timing. The sums are of the batches that passed, from each batch's own last line.

**What it found.** Two things, neither of them caught by the tests before it:

- *Ours, fixed.* Seed 7, on our patches before `e3ec331`: a write to a page below a file's hole, whose page was still on its way, failed (`EFAULT`, or `SIGBUS` through the mapping) instead of waiting for it. The fix is in patch 1, with a test of its own (`arriving::a_page_below_a_files_hole_is_waited_for`). Seed 7 passes since.
- *virtax's own, not fixed.* While pages are put away, a machine now and then reads an older value of a page than the one it last wrote. It happens on virtax v0.1.22 without our patches too, with no layer arriving (`VIRTAX_TRY_ARRIVING=0`): seed 461 read page 13 of machine 3 with an older value at word 173, the same through the mapping, the kernel and the module's read; and seed 448, repeated with seeds 448 to 463 beside three other runs, lost a write to page 35 of machine 1 after 481 s. It is rare: first seen only in batches that put pages away, it came later without them too, on virtax's own module as on ours (the long runs above): 2 schedules in 28,800 on ours, 1 in 43,200 on virtax's. Too few to tell whether ours loses more. A test that writes into pages being put away and nothing else (`writes_into_pages_being_put_away_are_kept`) lost nothing, so what else it needs is still open. virtax's #2225 and #2228 are close to it and are marked fixed in v0.1.22. Not reported to virtax yet.

**Mistakes planted on purpose.** `test/module/planted/run` puts each of nine mistakes into the module, runs the same 400 schedules on it with no pages put away (so that virtax's own lost write, seen without it only about once in 14,000 schedules or fewer, is unlikely to pass for a catch in 400), and takes it out again.

| Mistake | Caught? | What the test said, and after how long (with the build) |
|---|---|---|
| A fault asks storage for the next page, not its own | Yes | Seed 2: a page came 2.2 s after it was waited for, and storage was never asked for it (43 s) |
| A layer can be finished with pages missing | Yes | Seed 5: a layer said whole with 12 pages missing (21 s) |
| Storage lays a page again over one that is already here | Yes | Seed 1: the module's read gave storage's rubbish for a page (22 s) |
| A merge takes a layer still arriving | Yes | Seed 2: the merge went through where it must be refused (22 s) |
| A fault reads below a layer that was given up | Yes | Seed 4: a page read as zeros, which its layer has by then (22 s) |
| The module's read neither waits nor refuses a page on its way | Yes | Seed 4: the module's read gave zeros for a page still on its way (22 s) |
| A layer given up stays so when its pages come again | Yes | A machine over the layer handed in anew was refused (27 s) |
| Waiters are woken only when the whole layer is in | Yes | Seed 1: a page came 4.6 s after it was waited for, and storage was never asked for it (34 s) |
| A fault unmaps a page after letting go of its bucket's lock (virtax's #2238) | No | Every schedule passed (135 s). A narrow race, which the build thread found by reading the code |

Before the test checked asks and lateness, the two mistakes it now catches by them passed every byte and only made the schedules slow: asking for the next page took 795 s with 27 accesses late, and waking only for the whole layer 406 s with 2,322 late, where the schedules take about 2 minutes. The module's read without its wait alone was not a mistake the schedules could see: the look after it still refuses a page on its way, so the read went round until the page came, and every byte was right (479 s, 6 accesses late). With that refusal taken out too, it is the row above.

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

The same server, script and machine, after the upgrade; worker `009c5ea5e0be`. Medians of 3 sleeps and wakes, in `run/wake-0.1.21`. It was the baseline until v0.1.22.

| Machine | Sleep | Wake | First answer | of which loading | Loaded |
|---|---:|---:|---:|---:|---:|
| Nothing in use | 338 | 459 | 621 | 341 | 250 MiB |
| 1 GiB in use | 316 | 2,163 | 2,366 | 1,972 | 1,336 MiB |
| Redis with 2 million keys | 427 | 2,991 | 3,281 | 2,866 | 2,409 MiB |

The row with 1 GiB in use is a cached file here too. The single wakes of Redis took 2,675, 2,991 and 3,486 ms, so a difference of a few hundred ms says nothing. With 2 GiB in use the server had no room to wake the machine, and the parts with 3 GiB and with cached files did not run.

## Real programs, three ways, on virtax v0.1.21, 26 December 2026

The proof of what Himbernate does. *Released* is virtax v0.1.21 (worker `009c5ea5e0be`); *early* is our build with `learn = false`, so that a machine runs before its memory is whole; *learning* is our build as it is, with all eight patches (`5501a4f366b7`). In `run/film-1`.

Made with `test/wake/compare`: each program gets a machine with 2 CPUs and 3 GiB, 2.3 to 3.1 GiB of it in use, or 1.0 to 1.1 for Node. It sleeps, the host's file cache is dropped, and it wakes and is asked for something picked at random, whose right answer is known. The three ways take turns, each time with a new machine and 6 wakes, of which the first does not count, as nothing is learned before it. So each row is 10 wakes, by two machines: the median, and the least and most.

| Program | Way | Running | First right answer | 100 more answers | All memory here |
|---|---|---:|---:|---:|---:|
| Redis, 2 million keys | released | 4,662 (4,148 to 5,956) | 4,970 (4,418 to 6,274) | 5,682 (5,182 to 7,002) | 4,662 |
| | early | 272 (155 to 346) | 945 (630 to 1,147) | 3,006 (2,199 to 3,817) | 5,842 |
| | learning | 446 (358 to 715) | 840 (727 to 1,140) | 2,950 (2,259 to 3,908) | 5,519 |
| PostgreSQL, 10 million rows | released | 6,970 (5,607 to 8,890) | 7,752 (6,267 to 9,699) | 8,222 (6,714 to 10,225) | 6,970 |
| | early | 249 (148 to 343) | 1,670 (1,273 to 1,887) | 2,702 (2,148 to 3,186) | 5,309 |
| | learning | 338 (183 to 487) | 1,680 (1,295 to 2,459) | 2,742 (1,995 to 3,490) | 5,462 |
| Node, 2.5 million objects | released | 2,634 (1,503 to 3,489) | 2,948 (1,780 to 3,867) | 3,416 (2,203 to 4,546) | 2,634 |
| | early | 216 (144 to 364) | 859 (634 to 1,135) | 2,328 (1,677 to 3,620) | 3,128 |
| | learning | 366 (244 to 458) | 753 (621 to 950) | 1,740 (1,544 to 3,784) | 2,446 |

Times count from asking virtax to wake the machine. *100 more answers* is until all 101 are in. The same hundred take a machine that did not sleep about 0.6 s for Redis, 0.16 s for PostgreSQL and 0.27 s for Node: each answer starts a client in the machine.

What it says:

- The first answer comes 5.9 (Redis), 4.6 (PostgreSQL) and 3.9 times (Node) as soon as on virtax as released, and the hundred and first 1.9, 3.0 and 2.0 times.
- All of the memory is here about as soon as before: 22% sooner for PostgreSQL, 7% sooner for Node and 18% later for Redis.
- **Learning adds little here**, with a disk in the same server: the first answers of Redis and Node come 11% and 12% sooner with it, and PostgreSQL's no sooner. *See the slower disk below*, where it adds more.
- Putting a machine to sleep takes longer than on virtax as released: 0.78 s against 0.53 for Redis, 0.82 against 0.62 for PostgreSQL, 0.52 against 0.48 for Node.
- The server itself was slower in this run than a few hours before, for all three ways. That is why the ways take turns.

The same test on our sixth build (`a60bc77b9b00`, before memory was read in parts), in `run/compare-1` and `run/slow-1`, 14 wakes a row and 10 for Node:

| Program | First right answer: released | early | learning |
|---|---:|---:|---:|
| Redis | 3,982 | 676 | 705 |
| PostgreSQL | 5,605 | 1,546 | 1,379 |
| Node | 2,172 | 724 | 614 |

That is 5.6, 4.1 and 3.5 times as soon. So reading in parts changed little on this disk; it is for slower ones.

### On a slower disk, 26 December 2026

virtax keeps sleeping memory in a pool, which on a bigger cluster is often reached over a network. So here the storage server may read no more than 200 MB a second from its disk, for all three ways alike. Worker `5501a4f366b7`, our build with all eight patches, in `run/slow-3`; the same programs and machines as above, one machine for each row, 5 wakes of which the first does not count, so each row is the median of 4 wakes, and the least and most.

| Program | Way | Running | First right answer | 100 more answers | All memory here |
|---|---|---:|---:|---:|---:|
| Redis, 2 million keys | released | 12,655 (12,586 to 13,015) | 12,934 (12,905 to 13,385) | 13,681 (13,623 to 14,560) | 12,655 |
| | early | 185 (173 to 295) | 966 (864 to 1,069) | 3,452 (3,324 to 3,471) | 12,466 |
| | learning | 178 (144 to 432) | 742 (596 to 806) | 3,059 (2,965 to 3,279) | 12,461 |
| PostgreSQL, 10 million rows | released | 16,674 (16,517 to 17,125) | 17,453 (17,264 to 18,100) | 17,922 (17,776 to 18,580) | 16,674 |
| | early | 227 (208 to 259) | 2,514 (2,356 to 3,000) | 4,109 (3,999 to 4,746) | 16,832 |
| | learning | 268 (157 to 326) | 2,484 (2,292 to 2,527) | 3,689 (3,536 to 3,797) | 16,695 |

- The first answer comes 17 (Redis) and 7 times (PostgreSQL) as soon as on virtax as released, and the hundred and first 4.5 and 4.9 times.
- All of the memory is here as soon as before: within 2% either way.
- Learning helps more here than on the fast disk: 23% on the first answer of Redis, and 10 to 11% on the hundred and first of both. The first answer of PostgreSQL gets nothing from it.
- Reading a piece of memory in parts (patch 8) is most of what is new since `run/slow-2`, the same test on the sixth build (`a60bc77b9b00`): there the first answer took 1,127 ms for Redis and 3,357 for PostgreSQL, and the hundred and first 5,000 and 6,219, all with learning. Patch 7 is between the two builds as well, and we did not measure it alone.

### A web request that wakes a machine, 26 December 2026

virtax can wake a machine when a request comes for it, and holds that request for up to 10 seconds. Here the Node machine of the tables above (2.5 million objects, 1.0 to 1.2 GiB in use) sleeps behind such a host, with the pool at 200 MB/s, and a small machine on another network asks for one object over HTTPS. The time curl gives, all of the day's requests together but the first of each machine, before which nothing is learned, and but those of the next table, whose machines were idle for longer: `test/wake/request.py` in `run/request-1` and `run/request-2`, a copy of it that also logs what Node does (`run/why-1`), and the video's recordings (`run/film-2`, `run/film-3`). Worker `5501a4f366b7` as ours.

| Way | Requests | Median (least to most) | Mean | Slow ones |
|---|---:|---:|---:|---|
| released | 56 | 6,170 (5,724 to 18,770) | 6,498 | one, 18.8 s |
| early | 4 | 1,358 (908 to 16,195) | | one, 16.2 s |
| learning | 45 | 1,079 (767 to 16,340) | 2,620 | seven: 4.6, 6.3, 8.7, 10.0, 13.0, 16.2 and 16.3 s |

Every answer was right. Between one answer and the next sleep these machines were idle for 14 to 25 seconds, mostly 20.

**Left idle for longer, none was slow.** The same test with 75 idle seconds before each sleep (`run/idle-1`, `test/wake/request.py LABEL 31 75`, the same builds, every answer right):

| Way | Requests | Median (least to most) | Slow ones |
|---|---:|---:|---|
| released | 30 | 6,328 (5,741 to 7,291) | none |
| learning | 30 | 898 (734 to 2,541) | none |

If idling made no difference, none in 30 after 7 in 45 would come up about once in 44 times, so it is likely, not certain, that it helps. It fits the cause below.

**Why some take so long.** In the run that logged it, all three slow ones were Node's garbage collector, which looks through all of the machine's memory and answers nobody meanwhile. The two of 16 s seem to have begun just before the machine was put to sleep, so that it woke in the middle of one: they took 0.4 and 2.4 s longer than the machine had been awake. Awake, a collection takes this machine 1.5 to 1.9 s; just after a wake it takes far longer, on virtax as released too, for each page touched first costs about 50 µs on this server (see below). Asked to collect right after a wake, three times each (`run/gc-1`), until the answer after it:

| Pool | released | learning |
|---|---:|---:|
| 200 MB/s | 19,295 (17,289 to 20,532) | 15,525 (15,368 to 15,993) |
| as fast as the disk is | 15,553 (13,660 to 15,676) | 14,418 (14,051 to 15,060) |

So when it happens, the answer comes no later than on virtax as released. But **it happened more often with ours**, 7 of 45 times with learning against 1 of 56 (and 1 of 4 without learning), which is more than chance explains well. We don't know why. One guess: Node collects some seconds after it was busy, and our machines are put to sleep at another point of that, since they wake sooner. Another: a small collection, which nobody notices when all memory is here, waits for memory when it is not (the one of 4.6 s was such a one). A machine that sleeps because it was idle for a while meets it less often, as the 75 seconds show; we did not measure other lengths, nor programs that collect on a clock.

### What a first touch costs on this server

Reading 512 MiB for the first time after a wake takes a machine 9.1 s, and the second time 1.4 s, with all of it here (`run/faults2`). It is the same for virtax as released (14 and 2.2 s for 768 MiB, `run/mod-6`). The server is itself a virtual machine, so each page a machine touches first takes two hosts: of about 59 µs a page, our module's part is 3. On a server of one's own we expect much less, which is an estimate, not measured.

## How much memory Redis needs for its first answers

Measured on 25 December 2026 in a cloud container, without virtax: 2 million keys of 1,000 bytes, 2,168 MiB in memory. Pages touched, by clearing `/proc/<pid>/clear_refs` and reading `Referenced`.

| Reads of random keys | Memory touched |
|---:|---:|
| 1 | 4.2 MiB |
| 100 | 5.9 MiB |
| 1,000 | 22.7 MiB |
| 20,000 | 199 MiB |

This counts Redis alone, not the guest's kernel, so a real wake needs somewhat more.

## Safety: what we tried to break, on virtax v0.1.21, 26 December 2026

On our server, with `test/wake/hard.py`: a machine of 1.5 GiB with 768 MiB of random files in memory, whose checksums are compared, and a program that writes 64 MiB of numbers over and over and checks each one it reads back. Every wake started before the memory was whole where the table says *halfway*. No byte was wrong in any of them. `run/hard-5` is worker `1a48ab1a4b8c`; `run/hard-6` is worker `a60bc77b9b00`; `run/hard-7` is `5501a4f366b7`, the last build, with all eight patches.

| What | Times, in hard-5, hard-6 and hard-7 |
|---|---:|
| Sleep and wake in a row, every fifth time put to sleep again within 0.4 s of waking | 100, 20 and 20 |
| Captured halfway, copied, and the copy put to sleep and woken | 3, 3 and 3 |
| Storage server killed halfway | 4, 4 and 4 |
| Worker killed halfway | 4, 4 and 4 |

After a kill the files were read and right 23 to 33 s later. Most of that is not ours: systemd waits longer before each restart of a service that was killed often, 11 s the sixth time, and reading 768 MiB for the first time after a wake takes 14 s on this server with virtax as released too.

With the server nearly full it works too: machines holding 4.0 to 4.7 GiB of random files, on this server of 8 GB, with about 1.5 GiB free before each wake and mostly 250 to 630 MiB after it. 15 wakes, every byte right, the first answer after 535 to 1,487 ms (`hard.py full`, 10 in `run/full-1` with worker `a60bc77b9b00` and 5 in `run/hard-7`).

### Back to virtax as released, and forth

A machine of 1.5 GiB went to sleep on our build and woke on virtax as released, went to sleep there and woke on ours, three times round (`hard.py swap`, `run/swap-1`, worker `5501a4f366b7`). Every byte was right each time. Its first answer took 3.4 to 4.4 s on virtax as released and 0.7 to 1.3 s on ours.

### virtax's own soak

virtax tests sleeping and waking with a program of its own, `worker/try/hibernation-soak`: it takes machines on a random walk through sleeps, wakes, pauses, stops, starts, points and copies started from them, each of them full of numbered pages, and after every step that leaves a machine running it compares every one of those pages, its counter, its disk and its clock. We ran it unchanged from v0.1.21 (`test/soak 25`, `run/soak-1`), on our build with all eight patches, worker `5501a4f366b7`, with three machines and the storage server held to 200 MB/s, so that more steps meet memory still on its way.

**PASS**: 160 steps in 25 minutes, no failure, no refusal, no page wrong. 41 times a machine ran before all of its memory was there. Its steps with a move need a second server and were not run.

The 101 tests of the kernel module, 9 of them ours, all pass in a virtual machine with 4 processors on the server (`run/mod-6`).

## What virtax says of its own wakes

Not measured by us, and on far bigger servers (32 cores, a pool over NVMe/TCP), so not to be set beside our times. In [virtax's page on performance](https://github.com/boxd-sh/virtax/blob/f85b0ff05152321069ddb6eea0c3642dff36ffbe/docs/performance.md) of December 2026, no longer on its site, a 2 GiB machine wakes in 93 ms and an 8 GiB machine with 6 GiB written in 637 ms. [Its documentation](https://docs.virtax.dev/build/hibernate.md) says that a wake on a worker without the machine's memory "takes as long as bringing the memory there from the pool".
