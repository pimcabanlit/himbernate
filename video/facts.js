// Every fact the video shows, with where it comes from. scenes.js draws no number that is not here.
const facts = {
  // docs/results.md, "On virtax v0.1.22", "On a slower disk", run/time-22: medians of 4 wakes, Redis with 2 million keys, seconds.
  race: { released: { answer: 12.872, whole: 12.588 }, ours: { runs: 0.167, answer: 0.785, whole: 12.512 }, wakes: 4 },
  // docs/results.md, "Sealed memory", "What sealing costs a wake": from a pool at 200 MB/s, within 2% everywhere.
  sealCost: '2%',
  // docs/results.md, "How much memory Redis needs for its first answers": 4.2 of 2,168 MiB for one random key.
  needs: { answer: '4 MiB', all: '2.2 GiB', share: 4.2 / 2168 },
  // docs/results.md, "On virtax v0.1.22", "A web request that wakes a machine": the slow ones, of all, and how long
  // they took, on our build as it is (with learning) and on virtax as released (run/request-22, run/request-22-released);
  // then the same after 75 idle seconds before each sleep.
  slow: { ours: [1, 44, '6 s'], released: [0, 44], idle: 75, rested: [1, 30, '10 s'], restedReleased: [0, 30] },
  // docs/results.md, "On virtax v0.1.22", "Safety": run/safe-1, run/storage-why-2, run/safe-3.
  tried: [
    [100, 'sleeps and wakes. Every fifth time, back to sleep within 0.4 s'],
    [39, 'kills of the storage server or the worker, with memory still arriving'],
    [9, 'copies of a machine whose own memory was only half here'],
    [6, 'wakes in turns on virtax and on ours, each reading what the other saved'],
    [168, "steps of virtax's own soak test, unchanged, 65 with memory still arriving"],
  ],
  early: 65,
  // docs/results.md, "On virtax v0.1.22": first right answers, medians, seconds; the bigger Redis from "A bigger machine"
  // (run/big-2, 6 wakes each), PostgreSQL from run/time-22 (4 wakes each at 200 MB a second, 10 each on the fast disk); the
  // web request's are medians of 44 each (run/request-22, run/request-22-released).
  answers: [
    ['With storage of 200 MB a second', [['Redis, 3 million keys', 19.04, 0.761], ['PostgreSQL, 10 million rows', 17.37, 2.678], ['Web request, Node', 6.252, 0.954]]],
    ['With a fast disk in the server', [['Redis, 2 million keys', 3.27, 0.543], ['PostgreSQL', 5.075, 1.171], ['Node, 2.5 million objects', 1.665, 0.622]]],
  ],
  version: 'virtax 0.1.22',
  repo: 'github.com/pimcabanlit/himbernate',
};
