// Every fact the video shows, with where it comes from. scenes.js draws no number that is not here.
const facts = {
  // docs/results.md, "On a slower disk", run/slow-3: medians of 4 wakes, Redis with 2 million keys, seconds.
  race: { released: { answer: 12.934, whole: 12.655 }, ours: { runs: 0.18, answer: 0.742, whole: 12.46 }, wakes: 4 },
  // docs/results.md, "How much memory Redis needs for its first answers": 4.2 of 2,168 MiB for one random key.
  needs: { answer: '4 MiB', all: '2.2 GiB', share: 4.2 / 2168 },
  // docs/results.md, "A web request that wakes a machine": the slow ones, of all, and how long they took, on
  // our build as it is (with learning) and on virtax as released.
  // after about 20 idle seconds; and how many were asked after 75 (run/idle-1), of which none was slow.
  slow: { ours: [7, 45, '5 to 16 s'], released: [1, 56, '19 s'], idle: [20, 75], rested: 30 },
  // docs/results.md, "Safety", "Back to virtax as released, and forth", and "virtax's own soak".
  tried: [
    [140, 'sleeps and wakes. Every fifth time, back to sleep within 0.4 s'],
    [24, 'kills of the storage server or the worker, with memory still arriving'],
    [9, 'copies of a machine whose own memory was only half here'],
    [6, 'wakes in turns on virtax and on ours, each reading what the other saved'],
    [160, "steps of virtax's own soak test, unchanged, 41 with memory still arriving"],
  ],
  early: 41,
  // docs/results.md: first right answers, medians, seconds; run/slow-3 (4 wakes each) and run/film-1 (10 each); the web request's are medians of 56 and 45.
  answers: [
    ['With storage of 200 MB a second', [['Redis, 2 million keys', 12.934, 0.742], ['PostgreSQL, 10 million rows', 17.453, 2.484], ['Web request, Node', 6.17, 1.079]]],
    ['With a fast disk in the server', [['Redis', 4.97, 0.84], ['PostgreSQL', 7.752, 1.68], ['Node, 2.5 million objects', 2.948, 0.753]]],
  ],
  repo: 'github.com/pimcabanlit/himbernate',
};
