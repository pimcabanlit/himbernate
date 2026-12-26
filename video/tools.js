// What the scenes are drawn with: colours, letters, the memory squares that run through the whole video, and the
// recorded terminals.
const canvas = document.getElementById('film'), draw = canvas.getContext('2d');
const hex = (code) => [1, 3, 5].map((at) => parseInt(code.slice(at, at + 2), 16));
const COLOR = { back: '#0f131a', panel: '#171d28', line: '#2f394b', text: '#eef2f8', soft: '#a3afc2', ours: '#ffb454', theirs: '#7aa2e6', good: '#7fd98f', bad: '#ff6b70' };
const CELL = { empty: hex('#252d3c'), asleep: hex('#303b50'), theirs: hex('#5583c9'), ours: hex('#a8752f'), learned: hex('#ffb454'), waited: hex('#ff6b70'), good: hex('#7fd98f') };

const clamp = (at, low = 0, high = 1) => Math.min(high, Math.max(low, at));
const ease = (at) => { const p = clamp(at); return p < 0.5 ? 4 * p * p * p : 1 - (2 - 2 * p) ** 3 / 2; };
const out = (at) => 1 - (1 - clamp(at)) ** 3;
const mix = (from, to, share) => from + (to - from) * share;
const rnd = (nth, salt = 0) => { const value = Math.sin(nth * 127.1 + salt * 311.7) * 43758.5453; return value - Math.floor(value); };
/** 0 before `from`, 1 between, 0 after `to`, with soft ends. */
const during = (t, from, to, soft = 0.35) => Math.min(ease((t - from) / soft), ease((to - t) / soft));

const set = (color, alpha = 1) => { draw.fillStyle = color; draw.globalAlpha = alpha; };
const pieces = (words) => words.split(/(<\/?\w+>)/).reduce((all, part) => {
  const tag = part.match(/^<(\/?)(\w+)>$/);
  if (tag) all.now = tag[1] ? null : tag[2]; else if (part) all.list.push([part, all.now]);
  return all;
}, { list: [], now: null }).list;

/** Writes `words`, in which <ours>, <theirs>, <good>, <bad>, <soft> and <b> mark some; answers how wide they are. */
function write(words, x, y, size, { font = 'Sans', bold = false, color = 'text', alpha = 1, align = 'left', only = false } = {}) {
  const parts = pieces(words).map(([said, tag]) => ({ said, tag, face: `${bold || tag === 'b' || (tag && tag !== 'soft') ? '700 ' : ''}${size}px ${font}` }));
  let wide = 0;
  for (const part of parts) { draw.font = part.face; part.wide = draw.measureText(part.said).width; wide += part.wide; }
  if (only || alpha <= 0.003) return wide;
  let at = align === 'center' ? x - wide / 2 : align === 'right' ? x - wide : x;
  for (const { said, tag, face, wide: own } of parts) {
    draw.font = face;
    set(COLOR[tag === 'b' ? color : tag] || COLOR[color] || color, alpha);
    draw.fillText(said, at, y);
    at += own;
  }
  return wide;
}
/** `words` in at most two lines of about the same length, or in one if they fit in `most`; or as they are broken. */
function lines(words, size, most, options) {
  if (words.includes('\n')) return words.split('\n');
  if (write(words, 0, 0, size, { ...options, only: true }) <= most) return [words];
  const all = words.split(' ');
  let best = null;
  for (let cut = 1; cut < all.length; cut++) {
    let first = all.slice(0, cut).join(' '), second = all.slice(cut).join(' ');
    const open = [...first.matchAll(/<(\/?)(\w+)>/g)].at(-1);
    if (open && !open[1]) { first += `</${open[2]}>`; second = `<${open[2]}>${second}`; }
    const widest = Math.max(...[first, second].map((line) => write(line, 0, 0, size, { ...options, only: true })));
    if (!best || widest < best.widest) best = { widest, both: [first, second] };
  }
  return best.both;
}
function panel(x, y, w, h, alpha = 1, color = COLOR.panel, edge = COLOR.line) {
  if (alpha <= 0.003) return;
  draw.beginPath(); draw.roundRect(x, y, w, h, 18);
  if (color) { set(color, alpha); draw.fill(); }
  if (edge) { draw.strokeStyle = edge; draw.lineWidth = 2.5; draw.globalAlpha = alpha; draw.stroke(); }
}
function ring(x, y, at, color, size = 500) {
  if (at <= 0 || at >= 1) return;
  draw.beginPath(); draw.arc(x, y, 20 + out(at) * size, 0, 7);
  draw.strokeStyle = color; draw.lineWidth = 10 * (1 - at) + 1; draw.globalAlpha = (1 - at) ** 1.5; draw.stroke();
}
/** An outline that leaves a w by h box. */
function pulse(x, y, w, h, at, color) {
  if (at <= 0 || at >= 1) return;
  const far = 6 + out(at) * 34;
  draw.beginPath(); draw.roundRect(x - w / 2 - far, y - h / 2 - far, w + far * 2, h + far * 2, 14 + far / 2);
  draw.strokeStyle = color; draw.lineWidth = 9 * (1 - at) + 1; draw.globalAlpha = (1 - at) ** 1.3; draw.stroke();
}
const glows = {};
function glow(x, y, size, color, alpha) {
  if (alpha <= 0.003) return;
  const key = color;
  if (!glows[key]) {
    const made = glows[key] = new OffscreenCanvas(256, 256), pen = made.getContext('2d'), fade = pen.createRadialGradient(128, 128, 0, 128, 128, 128);
    const [r, g, b] = hex(color);
    for (let nth = 0; nth <= 10; nth++) fade.addColorStop(nth / 10, `rgba(${r},${g},${b},${(1 - nth / 10) ** 2.2})`);
    pen.fillStyle = fade; pen.fillRect(0, 0, 256, 256);
  }
  draw.globalAlpha = alpha; draw.drawImage(glows[key], x - size, y - size, size * 2, size * 2);
}

// The squares. Each of the two sets is a machine's memory, 40 by 28, and goes from place to place through the video.
const ACROSS = 40, DOWN = 28, ALL = ACROSS * DOWN;
const grid = (cx, cy, pitch, full = 0.84) => (nth) => ({ x: cx + (nth % ACROSS - (ACROSS - 1) / 2) * pitch, y: cy + (Math.floor(nth / ACROSS) - (DOWN - 1) / 2) * pitch, w: pitch * full, h: pitch * full });

class Squares {
  constructor() { this.places = []; this.paints = []; }
  /** From second `at` the squares go to `place(nth, t)`, within `long` seconds, the last leaving `apart` later. */
  go(at, place, long = 0.8, apart = 0.5, order = (nth) => rnd(nth)) { this.places.push({ at, place, long, apart, order }); return this; }
  /** From second `at` they take the colour [r, g, b, alpha] that `paint(nth, t)` says. */
  paint(at, paint, long = 0.5, apart = 0, order = (nth) => rnd(nth, 2)) { this.paints.push({ at, paint, long, apart, order }); return this; }
  static now(steps, nth, t, value) {
    let last = steps.length - 1;
    while (last > 0 && steps[last].at > t) last--;
    const step = steps[last], share = last ? ease((t - step.at - step.apart * step.order(nth)) / step.long) : 1;
    const to = value(step), from = share < 1 ? value(steps[last - 1]) : null;
    return { to, from, share };
  }
  draw(t) {
    for (let nth = 0; nth < ALL; nth++) {
      const color = Squares.now(this.paints, nth, t, (step) => step.paint(nth, t));
      const at = (key) => (color.from ? mix(color.from[key], color.to[key], color.share) : color.to[key]);
      const alpha = at(3);
      if (alpha < 0.004) continue;
      const place = Squares.now(this.places, nth, t, (step) => step.place(nth, t));
      const own = (key) => (place.from ? mix(place.from[key], place.to[key], place.share) : place.to[key]);
      const bend = place.from ? Math.sin(place.share * Math.PI) * (rnd(nth, 5) - 0.5) * 90 : 0;
      const w = own('w'), h = own('h'), x = own('x') + bend * 0.6, y = own('y') + bend;
      draw.globalAlpha = alpha;
      draw.fillStyle = `rgb(${at(0) | 0},${at(1) | 0},${at(2) | 0})`;
      if (Math.min(w, h) > 12) { draw.beginPath(); draw.roundRect(x - w / 2, y - h / 2, w, h, Math.min(w, h) * 0.16); draw.fill(); } else draw.fillRect(x - w / 2, y - h / 2, w, h);
    }
  }
}

// A recorded terminal. xterm reads what the terminal said, as a real one would; its letters are then drawn from there.
const TERMINAL = { 2: COLOR.good, 10: COLOR.good, 4: '#6f9bea', 245: COLOR.soft };
/** The window a recording is shown in, black as a terminal is, which says that it is one and how fast it plays. */
function recorder(x, y, w, h, speed, t, alpha) {
  panel(x, y, w, h, alpha, '#0a0a0a', '#8a94a6');
  draw.save(); draw.beginPath(); draw.roundRect(x, y, w, h, 18); draw.clip();
  set('#2b3240', alpha); draw.fillRect(x, y, w, 56); draw.restore();
  set(COLOR.bad, alpha * (0.6 + 0.4 * Math.cos(t * Math.PI))); draw.beginPath(); draw.arc(x + 32, y + 28, 11, 0, 7); draw.fill();
  write('REAL RECORDING FROM OUR SERVER', x + 56, y + 38, 28, { bold: true, alpha });
  write(speed, x + w - 24, y + 38, 28, { align: 'right', alpha });
}
class Recorded {
  static async read(recording) {
    const it = new Recorded(), term = new Terminal({ cols: recording.columns, rows: recording.rows, scrollback: 0, allowProposedApi: true });
    it.screens = [[0, []]];
    for (const [time, said] of recording.events) {
      if (typeof said !== 'string') continue;
      await new Promise((done) => term.write(said, done));
      const rows = [];
      for (let row = 0; row < recording.rows; row++) {
        const line = term.buffer.active.getLine(row), runs = [];
        for (let column = 0; column < recording.columns; column++) {
          const cell = line.getCell(column), color = cell.isFgPalette() ? TERMINAL[cell.getFgColor()] || COLOR.text : COLOR.text, bold = !!cell.isBold();
          const last = runs.at(-1), letter = cell.getChars() || ' ';
          if (last && last.color === color && last.bold === bold) last.said += letter; else runs.push({ column, color, bold, said: letter });
        }
        rows.push(runs.filter((run) => run.said.trim()));
      }
      it.screens.push([time, rows]);
    }
    it.marks = (name) => recording.events.filter(([, what]) => what.mark === name).map(([time]) => time);
    /** When the terminal first showed `words`. */
    it.said = (words) => recording.events.find(([, what]) => typeof what === 'string' && what.includes(words))[0];
    return it;
  }
  /** Draws what it showed at `time`; `light(row, words)` is how bright a line is. */
  draw(time, x, y, size, tall, alpha = 1, light = () => 1) {
    const rows = this.screens.findLast(([at]) => at <= time)?.[1] || [];
    rows.forEach((runs, row) => {
      const words = runs.map((run) => run.said).join('');
      for (const { column, color, bold, said } of runs) {
        draw.font = `${bold ? '700 ' : ''}${size}px Mono`;
        set(color, alpha * light(row, words));
        // One at a time, as a terminal does: the font would join letters such as -- and ://.
        [...said].forEach((letter, nth) => { if (letter !== ' ') draw.fillText(letter, x + (column + nth) * size * 0.6, y + row * tall); });
      }
    });
  }
}
