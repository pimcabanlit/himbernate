// The video's scenes, each drawn from how far it is: seek(t) draws the picture at second t, and render asks for each.
// Terminals show recordings (video/record.py) at the speed they had. Numbers are from docs/results.md.
const stage = document.getElementById('stage'), caption = document.getElementById('caption');
const scenes = [];
const ease = (at) => (at <= 0 ? 0 : at >= 1 ? 1 : at * at * (3 - 2 * at));
const seconds = (time) => time.toFixed(2) + ' s';

/** Adds a scene of `length` seconds; `make` fills its section and answers what draws it at a time. */
function scene(length, captions, make) {
  const section = document.createElement('section');
  stage.append(section);
  const from = scenes.reduce((sum, other) => sum + other.length, 0);
  scenes.push({ from, length, captions, section, draw: make(section) || (() => {}) });
}

/** A terminal that shows `recording` up to a time, which only grows. */
function terminal(into, recording, size = 23) {
  const term = new Terminal({ cols: recording.columns, rows: recording.rows, fontSize: size, fontFamily: 'Mono', lineHeight: 1.25,
    cursorBlink: false, scrollback: 0, allowProposedApi: true,
    theme: { background: '#1a202b', foreground: '#e8edf5', cursor: '#1a202b', green: '#7fd08a', brightGreen: '#7fd08a' } });
  term.open(into);
  let next = 0;
  return async (time) => {
    let text = '';
    for (; next < recording.events.length && recording.events[next][0] <= time; next++)
      if (typeof recording.events[next][1] === 'string') text += recording.events[next][1];
    if (text) {
      await new Promise((done) => term.write(text, done));
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    }
    return next;
  };
}
const moments = (recording, name) => recording.events.filter(([, what]) => what.mark === name).map(([time]) => time);

let shown = null;
window.seek = async (time) => {
  const now = scenes.findLast((one) => one.from <= time) || scenes[0];
  if (now !== shown) {
    shown?.section.classList.remove('on');
    now.section.classList.add('on');
    shown = now;
  }
  const at = time - now.from;
  const words = now.captions.findLast(([from]) => from <= at)?.[1] || '';
  if (caption.said !== words) caption.innerHTML = `<p>${(caption.said = words)}</p>`;
  now.section.style.opacity = caption.style.opacity = Math.min(ease(at / 0.35), ease((now.length - at) / 0.35));
  return JSON.stringify([now.from, words, now.section.style.opacity, await now.draw(at)]);
};

scene(7, [[0, 'Team demidemi, virtax holiday hackathon 2026']], (section) => {
  section.style.justifyContent = 'center';
  section.innerHTML = `<h1>Himbernate</h1>
    <p style="font-size:52px;margin-top:36px;max-width:1500px;line-height:1.3">Big virtax machines sleep when nobody needs them,<br>and answer about a second after somebody does.</p>
    <p class="soft" style="margin-top:44px"><i>himbing</i>, Tagalog for deep sleep + <i>hibernate</i></p>`;
});

// What a wake does, drawn from the times measured for Redis, 2.3 GiB in use, with storage at 200 MB/s (docs/results.md).
const DRAWN = { released: { answer: 12.93, whole: 12.66 }, ours: { runs: 0.18, answer: 0.74, whole: 12.46 } };
scene(30, [
  [0, 'Waking a virtax machine &ldquo;takes as long as bringing the memory there from the pool&rdquo;, say its docs. <b>All</b> of it.'],
  [7, 'But a Redis with 2.2 GiB of data touches about <b>4 MiB</b> to answer one question.'],
  [13, 'Himbernate starts the machine at once. What it <b class="ours">used first last time</b> comes first.'],
  [19, 'If it <b class="bad">touches a page that is not here</b>, the kernel module holds it there, and storage brings that page next.'],
  [25, 'The rest comes behind it, and steps aside when the machine wants a processor.'],
], (section) => {
  section.innerHTML = `<h2>One wake, at half its speed <span class="soft" style="font-size:30px;font-weight:400;letter-spacing:0">Redis on a pool of 200 MB a second. Measured times, sketched squares.</span></h2><div class="two" style="gap:60px">
    ${['released', 'ours'].map((way) => `<div class="panel"><header><span class="${way === 'ours' ? 'ours' : 'theirs'}">${way === 'ours' ? 'Himbernate' : 'virtax 0.1.21'}</span>
    <span id="state-${way}"></span></header><canvas id="grid-${way}" width="800" height="560"></canvas>
    <p class="legend" style="margin-top:18px;font-size:26px;white-space:nowrap"><i style="background:#4d6fa3"></i>here${way === 'ours' ? ' <i style="background:#ffb454"></i>used first last time <i style="background:#f07178"></i>waited for' : ''}
    <i style="background:#262e3c"></i>still to come</p></div>`).join('')}</div>`;
  const ACROSS = 40, DOWN = 28, ALL = ACROSS * DOWN;
  let seed = 7;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const learned = new Map(), asked = new Map();
  while (learned.size < 40) learned.set(Math.floor(random() * ALL), 0.12 + learned.size * 0.018);
  for (const time of [0.95, 1.9, 2.6, 3.4, 4.1, 5.2]) asked.set(Math.floor((0.5 + random() * 0.5) * ALL), time);
  const paint = (way, time) => {
    const draw = section.querySelector(`#grid-${way}`).getContext('2d');
    draw.clearRect(0, 0, 800, 560);
    const share = time / DRAWN[way].whole;
    for (let cell = 0; cell < ALL; cell++) {
      let color = share * ALL > cell ? '#4d6fa3' : '#262e3c';
      if (way === 'ours') {
        if (learned.get(cell) <= time) color = '#ffb454';
        const at = asked.get(cell);
        if (at <= time) color = time < at + 0.4 ? '#f07178' : '#4d6fa3';
      }
      draw.fillStyle = color;
      draw.fillRect((cell % ACROSS) * 20 + 1, Math.floor(cell / ACROSS) * 20 + 1, 17, 17);
    }
  };
  return (at) => {
    const time = Math.max(0, at - 1) / 2;
    for (const way of ['released', 'ours']) {
      paint(way, time);
      const runs = time >= (DRAWN[way].runs ?? DRAWN[way].whole), answered = time >= DRAWN[way].answer;
      section.querySelector(`#state-${way}`).innerHTML = answered ? `<span class="good">answered after ${DRAWN[way].answer.toFixed(1)} s</span>`
        : runs ? '<span class="good">runs</span>' : `<span class="soft">waits, ${time.toFixed(1)} s</span>`;
    }
    return Math.round(at * 30);
  };
});

// A web request to a Node machine that sleeps, on both, from the moment it is sent.
if (recordings['request-released'] && recordings['request-learning'])
  scene(24, [
    [0, 'A web server with 2.5 million items in memory sleeps on both. Now somebody asks it for one.'],
    [9, 'Same server, same kind of machine, storage at 200 MB a second. Each is <b>the middle one of 7</b> wakes, not the best.'],
  ], (section) => {
    section.innerHTML = `<h2>A request wakes a sleeping machine</h2><div class="two">
      ${['released', 'learning'].map((way) => `<div class="panel"><header><span class="${way === 'learning' ? 'ours' : 'theirs'}">${way === 'learning' ? 'Himbernate' : 'virtax 0.1.21'}</span>
      <span class="clock" id="clock-${way}"></span></header><div class="terminal" id="term-${way}"></div></div>`).join('')}</div>`;
    const sides = ['released', 'learning'].map((way) => {
      const recording = recordings[`request-${way}`];
      return { way, play: terminal(section.querySelector(`#term-${way}`), recording, 23), sent: moments(recording, 'ran').at(-1), over: moments(recording, 'over').at(-1) };
    });
    return async (at) => {
      let state = '';
      for (const { way, play, sent, over } of sides) {
        const time = at - 4;
        const clock = section.querySelector(`#clock-${way}`), took = Math.min(Math.max(time, 0), over - sent);
        clock.textContent = seconds(took);
        clock.className = 'clock' + (time >= over - sent ? ' good' : '');
        state += clock.textContent + (await play(sent + time));
      }
      return state;
    };
  });

// The storage server killed while a machine runs on memory that still arrives; the wait is played faster, and says so.
if (recordings['killed-learning'])
  scene(25, [
    [0, 'It wakes, and runs. Then we <b class="bad">kill the storage server</b> while most of its memory is still on its way.'],
    [9, 'The machine waits for what it lacks. The storage server comes back, and goes on where it was.'],
    [18, 'Every page has its checksum checked before the machine sees it. <b class="good">No byte is wrong.</b>'],
  ], (section) => {
    section.innerHTML = `<h2>Kill it halfway</h2><div class="panel" style="flex:1"><header><span class="ours">Himbernate</span><span class="soft" id="speed"></span></header>
      <div class="terminal" id="term-killed"></div></div>`;
    const recording = recordings['killed-learning'], play = terminal(section.querySelector('#term-killed'), recording, 27);
    const asked = moments(recording, 'ran').at(-1) + 1, over = moments(recording, 'over').at(-1) - 1;
    const waits = 7, faster = Math.max(1, (over - asked) / waits), start = Math.max(0, asked - 8);
    return async (at) => {
      const slow = asked - start, time = at < slow ? start + at : at < slow + waits ? asked + (at - slow) * faster : over + at - slow - waits;
      const says = at > slow && at < slow + waits && faster > 1.1 ? `${faster.toFixed(0)} times faster than it was` : '';
      section.querySelector('#speed').textContent = says;
      return says + (await play(time));
    };
  });

// docs/results.md, "Safety": how often each was done, and that no byte was wrong in any.
const TRIED = [
  ['140', 'sleeps and wakes in a row, every fifth time back to sleep within 0.4 s of waking'],
  ['24', 'times the storage server or the worker killed while memory was still arriving'],
  ['9', 'copies started from a machine whose own memory was only half here'],
  ['6', 'wakes in turns on virtax as released and on ours, each reading what the other saved'],
  ['160', "steps of virtax's own soak, unchanged. 41 times a machine ran before its memory was whole"],
];
scene(18, [
  [0, 'We did our best to make it hand over wrong memory.'],
  [12, 'Every byte was compared, every time. <b class="good">None was wrong.</b>'],
], (section) => {
  section.innerHTML = `<h2>What else we did to it</h2><div class="tried">${TRIED.map(([times, what]) => `<b>${times}</b><p>${what}</p>`).join('')}</div>`;
  const cells = [...section.querySelectorAll('.tried > *')];
  return (at) => {
    const shown = cells.map((_, nth) => ease((at - 0.6 - Math.floor(nth / 2) * 1.9) / 0.5));
    cells.forEach((cell, nth) => { cell.style.opacity = shown[nth]; });
    return shown.join();
  };
});

// docs/results.md: the first right answer, medians.
const ANSWERS = [
  ['On a pool of 200 MB a second', 18, [['Redis, 2 million keys', 12.934, 0.742], ['PostgreSQL, 10 million rows', 17.453, 2.484]]],
  ['On a fast disk in the server', 18, [['Redis', 4.97, 0.84], ['PostgreSQL', 7.752, 1.68], ['Node, 2.5 million objects', 2.948, 0.753]]],
];
scene(18, [
  [0, 'Seconds from asking for the machine to its first right answer. Shorter is better.'],
  [9, 'Each number is the middle of 4 to 10 wakes, the ways taking turns on one server. Script and results are in the repo.'],
], (section) => {
  section.innerHTML = `<h2>First right answer after a wake</h2>
    <p class="legend"><i style="background:var(--bar-theirs)"></i>virtax 0.1.21 <i style="background:var(--bar-ours)"></i>Himbernate</p>
    ${ANSWERS.map(([title, most, rows]) => `<h3>${title}</h3>${rows.map(([name, theirs, ours]) => `<div class="bars"><span>${name}</span><div>
      ${[['theirs', theirs], ['ours', ours]].map(([who, value]) => `<div class="bar"><b data-share="${value / most}" style="background:var(--bar-${who})"></b><em>${value.toFixed(1)} s</em></div>`).join('')}
    </div></div>`).join('')}`).join('')}`;
  const bars = [...section.querySelectorAll('b[data-share]')];
  return (at) => {
    const grown = ease((at - 0.4) / 1.4);
    for (const bar of bars) bar.style.width = `${bar.dataset.share * 88 * grown}%`;
    return grown;
  };
});

scene(20, [
  [0, 'It is not a program on top of virtax. It changes virtax itself, in eight patches.'],
  [10, 'Turned off, or without what it needs, virtax does what it always did: load everything first.'],
], (section) => {
  section.innerHTML = `<h2>How it is built</h2><div class="cards">
    ${[
      ['Kernel module', 'Zig and C', 'Knows which pages are still to come. A processor that touches one sleeps until it is here, checked. Notes what is touched first.'],
      ['Storage engine', 'Rust', 'Brings what a machine waits for, then what it learned, then the rest. Reads 16 KiB where it read 1 MiB.'],
      ['Worker', 'Rust', 'Starts the machine once the list of pages is known. Keeps what was learned with the sleeping machine and its copies.'],
    ].map(([name, made, does]) => `<div class="panel"><header><span>${name}</span><span class="soft">${made}</span></header><p>${does}</p></div>`).join('')}</div>`;
});

scene(10, [[0, 'By Pim and Claude, team demidemi. <b>github.com/pimcabanlit/himbernate</b>']], (section) => {
  section.innerHTML = `<h2>What is not ours</h2><ul>
    <li><b>virtax</b>, by its team at boxd. Ours is what is in <code>patches/</code>.</li>
    <li>Running before memory is here: <b>Firecracker, QEMU, Cloud Hypervisor</b>.</li>
    <li>Recording what a wake touches and loading it first: <b>REAP</b> (2021) and <b>FaaSnap</b> (2022).</li>
    <li class="ours">New: both inside virtax, in its kernel module, where machines and their copies share memory.</li></ul>`;
});

window.filmLength = scenes.reduce((sum, one) => sum + one.length, 0);
