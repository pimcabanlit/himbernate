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

// What a wake does, drawn from the times measured for Redis with storage at 200 MB/s (docs/results.md).
const DRAWN = { released: { answer: 12.95, whole: 12.64 }, ours: { runs: 0.18, answer: 1.13, whole: 13.68 } };
scene(30, [
  [0, 'virtax puts a sleeping machine\'s memory away. To wake it, it first reads <b>all</b> of it back.'],
  [7, 'But a Redis with 2.2 GiB of data touches about <b>4 MiB</b> to answer one question.'],
  [13, 'Himbernate starts the machine at once. What it <b class="ours">used first last time</b> comes first.'],
  [19, 'If it <b class="bad">touches a page that is not here</b>, the kernel module holds it there, and storage brings that page next.'],
  [25, 'The rest comes behind it, and steps aside when the machine wants a processor.'],
], (section) => {
  section.innerHTML = `<h2>One wake, half as fast as it was</h2><div class="two" style="gap:60px">
    ${['released', 'ours'].map((way) => `<div class="panel"><header><span class="${way === 'ours' ? 'ours' : 'theirs'}">${way === 'ours' ? 'Himbernate' : 'virtax 0.1.21'}</span>
    <span id="state-${way}"></span></header><canvas id="grid-${way}" width="800" height="560"></canvas></div>`).join('')}</div>`;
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
        if (at <= time) color = time < at + 0.18 ? '#f07178' : '#7fd08a';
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

window.filmLength = scenes.reduce((sum, one) => sum + one.length, 0);
