// The video, drawn from the second it is at: seek(t) draws the picture, and render asks for each. The numbers are in
// facts.js; the terminals show recordings (record.py). `cues` tells sound.py what happens when.
// The scenes in their order, and their seconds: first that it runs, how fast, and what a kill does; then why, and how.
const LONG = { name: 6, request: 14.6, kill: 18.3, sealed: 15, need: 11.5, race: 16.4, replay: 16, built: 25.5, tried: 20.5, answers: 19.2, credits: 10, end: 6.5 };
const AT = {};
let filmLength = 0;
for (const [name, long] of Object.entries(LONG)) { AT[name] = filmLength; filmLength = Math.round((filmLength + long) * 100) / 100; }
window.filmLength = filmLength;
const cues = window.cues = [], captions = [];
const cue = (time, kind, more = {}) => cues.push({ time: Math.round(time * 1000) / 1000, kind, ...more });
/** A line at the foot of the picture, from second `from` to `to` of a scene. */
const say = (scene, from, to, words) => captions.push({ from: AT[scene] + from, to: AT[scene] + to, words });
const ours = new Squares(), theirs = new Squares(), tape = {};
const plain = (color, alpha = 1) => () => [...color, alpha];
const LEFT = 500, RIGHT = 1420, MIDDLE = 455;

// The machine asleep: what the squares are before they are anything else. ----------------------------------------------
const breath = (nth, t) => 0.62 + 0.3 * Math.sin(t * 1.5 + (nth % ACROSS) * 0.09 + Math.floor(nth / ACROSS) * 0.13);
ours.go(-2, grid(960, 455, 25)).paint(-2, (nth, t) => [...CELL.asleep, breath(nth, t)]);

// 2. The name, made of the same squares. ------------------------------------------------------------------------------
const LETTERS = { H: '10001 10001 10001 11111 10001 10001 10001', I: '111 010 010 010 010 010 111', M: '10001 11011 10101 10101 10001 10001 10001', B: '11110 10001 10001 11110 10001 10001 11110',
  E: '11111 10000 10000 11110 10000 10000 11111', R: '11110 10001 10001 11110 10100 10010 10001', N: '10001 11001 10101 10011 10001 10001 10001', A: '01110 10001 10001 11111 10001 10001 10001', T: '11111 00100 00100 00100 00100 00100 00100' };
const spelled = [];
{
  let column = 0;
  for (const letter of 'HIMBERNATE') {
    const rows = LETTERS[letter].split(' ');
    rows.forEach((row, down) => [...row].forEach((on, across) => { if (on === '1') for (let part = 0; part < 4; part++) spelled.push([(column + across) * 2 + part % 2, down * 2 + (part >> 1)]); }));
    column += rows[0].length + 1;
  }
  spelled.wide = (column - 1) * 2;
  spelled.sort((a, b) => a[1] - b[1] || a[0] - b[0]);
}
const nameAt = (cy, pitch) => (nth) => {
  const at = spelled[nth];
  if (!at) return { x: 960 + (rnd(nth) - 0.5) * 1900, y: cy + (rnd(nth, 3) - 0.5) * 900, w: 3, h: 3 };
  return { x: 960 + (at[0] - (spelled.wide - 1) / 2) * pitch, y: cy + (at[1] - 6.5) * pitch, w: pitch * 0.86, h: pitch * 0.86 };
};
const named = (nth, t) => [...CELL.learned, nth < spelled.length ? 0.93 + 0.07 * Math.sin(t * 2.2 - (spelled[nth][0]) * 0.07) : 0];
ours.go(AT.name, nameAt(330, 13.6), 0.9, 0.5).paint(AT.name, named, 0.7, 0.3);
cue(AT.name + 0.6, 'name');
function name(t) {
  const at = t - AT.name;
  write('Big virtax machines that sleep sealed,', 960, 630, 54, { align: 'center', bold: true, alpha: during(at, 0.6, LONG.name) });
  write('and answer about a second after being asked.', 960, 704, 54, { align: 'center', bold: true, alpha: during(at, 0.7, LONG.name) });
  write('Team demidemi, virtax holiday hackathon 2026', 960, 985, 34, { align: 'center', color: 'soft', alpha: during(at, 1.2, LONG.name - 0.1) });
}

// 3. How little an answer needs. --------------------------------------------------------------------------------------
const NEEDED = Math.round(facts.needs.share * ALL), needed = new Set([13 * ACROSS + 27, 19 * ACROSS + 11].slice(0, NEEDED));
ours.go(AT.need, grid(960, 440, 25), 0.9, 0.5);
theirs.paint(AT.need, plain(CELL.theirs, 0), 0.4);
ours.paint(AT.need, plain(CELL.theirs, 0.9), 0.8, 0.5);
const PICKED = AT.need + 8;
ours.paint(PICKED, (nth) => (needed.has(nth) ? [...CELL.learned, 1] : [...CELL.theirs, 0.22]), 0.5);
cue(PICKED, 'pick');
say('need', 0.3, 5.3, 'It works <ours>inside virtax</ours>, where copies share memory.');
say('need', 5.4, 11.6, `Redis, with ${facts.needs.all} of data, touches about <ours>${facts.needs.answer}</ours> to answer one question.`);
function need(t) {
  const alpha = during(t, PICKED + 0.1, AT.race + 0.1);
  for (const nth of needed) { const at = grid(960, 440, 25)(nth); glow(at.x, at.y, 120, COLOR.ours, alpha * 0.8); ring(at.x, at.y, (t - PICKED - 0.1) / 1, COLOR.ours, 120); }
  write('all of its memory', 440, 455, 36, { align: 'right', color: 'soft', alpha: during(t, AT.need + 5.6, AT.race) });
  ['kernel module', 'storage engine', 'worker'].forEach((part, nth) => { const come = during(t, AT.need + 1 + nth * 0.5, AT.need + 5.3), x = 460 + nth * 340; panel(x, 836, 320, 70, come, COLOR.panel, COLOR.ours); write(part, x + 160, 882, 34, { align: 'center', bold: true, color: 'ours', alpha: come }); });
  write('<ours>what one answer needs</ours>', 1480, 455, 36, { alpha });
}

// 4. The two of them, as fast as they were. ---------------------------------------------------------------------------
const RACE = facts.race, GO = AT.race + 1.3, WON = GO + RACE.ours.answer, LOST = GO + RACE.released.answer;
const learned = new Map(), touched = new Map([[24 * ACROSS + 31, 0.52]]);
for (let nth = 0; learned.size < 40; nth++) learned.set(Math.floor(rnd(nth, 9) * ALL), 0.16 + learned.size * 0.0078);
for (const [nth, time] of [0.95, 1.9, 2.6, 3.4, 4.1, 5.2].entries()) touched.set(Math.floor((0.55 + rnd(nth, 11) * 0.45) * ALL), time);
const filled = { theirs: (nth, time) => (nth < ALL * time / RACE.released.whole ? [...CELL.theirs, 1] : [...CELL.empty, 1]),
  ours: (nth, time) => {
    if (touched.has(nth) && time >= touched.get(nth)) return time < touched.get(nth) + 0.11 ? [...CELL.waited, 1] : [...CELL.learned, 1];
    if (learned.has(nth) && time >= learned.get(nth)) return [...CELL.learned, 1];
    return nth < ALL * time / RACE.ours.whole ? [...CELL.ours, 1] : [...CELL.empty, 1];
  } };
ours.go(AT.race - 0.1, grid(RIGHT, MIDDLE, 20), 0.9, 0.2).paint(AT.race - 0.1, (nth, t) => filled.ours(nth, Math.max(0, t - GO)), 0.7);
theirs.go(AT.race - 0.1, grid(960, 440, 25), 0.01, 0).go(AT.race - 0.05, grid(LEFT, MIDDLE, 20), 0.9, 0.2).paint(AT.race - 0.1, (nth, t) => filled.theirs(nth, Math.max(0, t - GO)), 0.6);
cue(GO, 'go'); cue(WON, 'answer'); cue(LOST, 'late');
say('race', 0.2, 2.04, 'Wake both.');
say('race', 2.04, 5.8, `Himbernate <ours>answers after ${RACE.ours.answer.toFixed(1)} s</ours>. virtax is still loading.`);
say('race', 5.8, 14, 'A wake there &ldquo;takes as long as bringing the memory there from the pool&rdquo;, say its docs.'.replaceAll('&ldquo;', '“').replaceAll('&rdquo;', '”'));
say('race', 14, 16.5, `${RACE.released.answer.toFixed(1)} s, and ${RACE.ours.answer.toFixed(1)} s.`);
const legend = (x, y, items, alpha) => { for (const [color, said] of items) { set(`rgb(${color})`, alpha); draw.fillRect(x, y - 21, 22, 22); x += 34 + write(said, x + 34, y, 28, { color: 'soft', alpha }) + 30; } };
/** The clock and its name above a machine; the clock turns green, and jumps, when it is `over`. */
function clock(x, y, label, time, over, alpha, size = 100, wide = 800) {
  const done = time >= over, jump = done ? 1 + 0.22 * (1 - out((time - over) / 0.6)) : 1;
  write(label, x, y, 50, { bold: true, alpha });
  write(`${Math.min(time, over).toFixed(1)} s`, x + wide, y, size * jump, { font: 'Mono', bold: true, align: 'right', color: done ? 'good' : 'text', alpha });
}
function race(t) {
  const alpha = during(t, AT.race + 0.5, AT.replay + 0.1), time = Math.max(0, t - GO);
  clock(100, 140, `<theirs>${facts.version}</theirs>`, time, RACE.released.answer, alpha);
  clock(1020, 140, '<ours>Himbernate</ours>', time, RACE.ours.answer, alpha);
  legend(100, 782, [[CELL.theirs, 'here'], [CELL.empty, 'still to come']], alpha);
  legend(1020, 782, [[CELL.learned, 'came first'], [CELL.ours, 'here'], [CELL.empty, 'still to come']], alpha);
  draw.save(); draw.setTransform(1, 0, 0, 1, 0, 0);
  write(`Redis, 2 million keys, storage at 200 MB a second. The middle of ${RACE.wakes} wakes each. Real speed. Measured times, sketched squares.`, 960, 846, 29, { align: 'center', color: 'soft', alpha });
  draw.restore();
  pulse(RIGHT, MIDDLE, 800, 560, (t - WON) / 0.9, COLOR.good); glow(RIGHT, MIDDLE, 700, COLOR.good, 0.35 * during(t, WON, WON + 0.9, 0.3));
  pulse(LEFT, MIDDLE, 800, 560, (t - LOST) / 0.9, COLOR.theirs);
}

// 5. The first second again, slowly, each word at what it is about. ---------------------------------------------------
const SLOWER = 12, AGAIN = AT.replay + 1.1, slowly = (t) => Math.max(0, (t - AGAIN) / SLOWER);
theirs.paint(AT.replay - 0.1, plain(CELL.empty, 0), 0.5);
ours.go(AT.replay, grid(760, MIDDLE, 25), 0.9, 0.2).paint(AT.replay, (nth, t) => filled.ours(nth, slowly(t)), 0.6);
const TOUCH = AGAIN + 0.52 * SLOWER;
cue(AT.replay, 'back'); cue(AGAIN + RACE.ours.runs * SLOWER, 'runs'); cue(TOUCH, 'touch'); cue(TOUCH + 0.11 * SLOWER, 'here'); cue(AGAIN + RACE.ours.answer * SLOWER, 'answer');
for (const [nth, time] of [...learned.values()].entries()) if (nth % 4 === 0) cue(AGAIN + time * SLOWER, 'tick', { nth: nth / 4 });
say('replay', 0.3, 3.2, 'Himbernate starts the machine at once.');
say('replay', 3.2, 6.7, 'What it <ours>used first last time</ours> comes first.');
say('replay', 6.7, 11.3, 'If it <bad>touches a missing page</bad>, it waits for that one alone.');
say('replay', 11.3, 16.3, 'The rest comes behind, and steps aside when the machine wants a processor.');
function replay(t) {
  const alpha = during(t, AT.replay + 0.6, AT.built + 0.05), time = slowly(t);
  write(`${Math.min(time, RACE.ours.answer).toFixed(2)} s`, 1340, 250, 116, { font: 'Mono', bold: true, alpha, color: time >= RACE.ours.answer ? 'good' : 'text' });
  write(`${SLOWER} times slower than it was`, 1340, 310, 32, { color: 'soft', alpha });
  const steps = [[RACE.ours.runs, 'The machine runs', 'text'], [0.52, 'It touches a missing page', time < 0.63 ? 'bad' : 'text'], [RACE.ours.answer, 'It answers', 'good']];
  steps.forEach(([when, said, color], nth) => write(said, 1340, 420 + nth * 66, 40, { bold: true, color, alpha: alpha * ease((time - when) * SLOWER / 0.4) }));
  legend(260, 850, [[CELL.learned, 'came first'], [CELL.waited, 'waited for'], [CELL.ours, 'here'], [CELL.empty, 'still to come']], alpha);
  write('Sketched squares', 1340, 780, 28, { color: 'soft', alpha });
  const at = grid(760, MIDDLE, 25)(24 * ACROSS + 31);
  glow(at.x, at.y, 130, COLOR.bad, during(t, TOUCH, TOUCH + 0.11 * SLOWER, 0.25)); ring(at.x, at.y, (t - TOUCH) / 0.9, COLOR.bad, 130); ring(at.x, at.y, (t - TOUCH - 0.11 * SLOWER) / 0.9, COLOR.ours, 130);
  pulse(760, MIDDLE, 1000, 700, (t - AGAIN - RACE.ours.answer * SLOWER) / 0.9, COLOR.good);
}

// 6. A web request, as recorded. --------------------------------------------------------------------------------------
let SENT = AT.request + 5.2;
const curl = {};
ours.go(AT.request, grid(1050, 136, 2.9), 0.9, 0.2).paint(AT.request, (nth, t) => (t < SENT + (curl.learning || 9) ? [...CELL.asleep, breath(nth, t)] : [...CELL.good, 1]), 0.6);
theirs.go(-2, nameAt(330, 13.6)).paint(-2, plain(CELL.empty, 0)).go(AT.request, grid(105, 136, 2.9), 0.9, 0.2).paint(AT.request, (nth, t) => (t < SENT + (curl.released || 9) ? [...CELL.asleep, breath(nth, t)] : [...CELL.good, 1]), 0.6);
function requestCues() {
  for (const way of ['released', 'learning']) curl[way] = Number(recordings[`request-${way}`].events.map(([, what]) => what).join('').match(/200, ([\d.]+) s/)[1]);
  cue(SENT, 'request'); cue(SENT + curl.learning, 'answer'); cue(SENT + curl.released, 'late');
  say('request', 0.1, 5, '<good>Real recordings</good> from our server: a web server with 2.5 million items sleeps.');
  say('request', 5, 7.5, 'Somebody asks for one item.');
  say('request', 7.5, 11.5, 'Same server. Each is the middle one of 7 wakes.');
  const { slow } = facts;
  say('request', 11.8, 14.7, `<ours>${curl.learning.toFixed(1)} s</ours>, against ${curl.released.toFixed(1)} s.`);
  say('answers', 10.1, 18.9, `Web requests: <ours>${slow.ours[0]} of ${slow.ours[1]}</ours> took ${slow.ours[2]} (virtax: ${slow.released[0]} of ${slow.released[1]}).\nIdle ${slow.idle} s first: <ours>${slow.rested[0]} of ${slow.rested[1]}</ours> took ${slow.rested[2]} (virtax: ${slow.restedReleased[0]} of ${slow.restedReleased[1]}).`);
}
function request(t) {
  const alpha = during(t, AT.request + 0.35, AT.kill + 0.05);
  for (const [way, x, label] of [['released', 30, `<theirs>${facts.version}</theirs>`], ['learning', 975, '<ours>Himbernate</ours>']]) {
    const it = tape[`request-${way}`], sent = it.marks('ran').at(-1), time = t - SENT, took = curl[way], done = time >= took;
    write(label, x + 150, 128, 42, { bold: true, alpha });
    write(done ? '<good>answered</good>' : time > 0 ? 'asked' : 'asleep', x + 150, 174, 32, { color: 'soft', alpha });
    const jump = done ? 1 + 0.06 * (1 - out((time - took) / 0.6)) : 1;
    write(`${clamp(time, 0, took).toFixed(2)} s`, x + 911, 178, 122 * jump, { font: 'Mono', bold: true, align: 'right', color: done ? 'good' : 'text', alpha });
    recorder(x, 222, 915, 606, 'real speed', t, alpha);
    it.draw(sent + time, x + 20, 318, 27, 40, alpha);
  }
  write('Storage at 200 MB a second. Only the typing is scripted: the rest is what our server printed, when it did.', 960, 876, 28, { align: 'center', color: 'soft', alpha });
}

// 7. The storage server is killed. The terminal is recorded; the squares are a sketch. --------------------------------
const PLAY = AT.kill + 3.4, FASTER = 2;
let KILL = 0, WAITS = 0, BACK = 0, OKS = [];
const takes = (t) => (t < WAITS ? t - PLAY : WAITS - PLAY + (t - WAITS) * FASTER);
function killCues() {
  const it = tape['killed-learning'], asked = it.marks('ran').at(-1), when = (time) => (time <= asked ? PLAY + time : PLAY + asked + (time - asked) / FASTER);
  WAITS = PLAY + asked; KILL = when(it.said('is running') + 0.03); OKS = [1, 2, 3, 4].map((nth) => when(it.said(`file-${nth}: OK`))); BACK = WAITS + 0.6;
  cue(KILL, 'kill'); cue(BACK, 'back'); OKS.forEach((time, nth) => cue(time, 'ok', { nth }));
  say('kill', 0.2, 5.7, 'Now we <bad>kill the storage server</bad>, with most of the memory still on its way.');
  say('kill', 5.7, 8.8, 'The machine waits for what it lacks.');
  say('kill', 8.8, 11.9, 'Storage comes back and carries on.');
  say('kill', 11.9, OKS[3] - AT.kill, 'Every page is checked before the machine sees it.');
  say('kill', OKS[3] - AT.kill, 18.4, '<good>No byte is wrong.</good>');
  const got = (t) => (t < KILL ? 0.05 * clamp((t - PLAY - 1.9) / 0.15) : t < BACK ? 0.05 : Math.min(1, 0.05 + (t - BACK) / (OKS[3] - BACK - 0.6)));
  ours.go(AT.kill, grid(290, 668, 11.5), 0.9, 0.2).paint(AT.kill, (nth, t) => (nth < got(t) * ALL ? [...CELL.ours, 1] : learned.has(nth) && t > PLAY + 1.85 ? [...CELL.learned, 1] : [...CELL.empty, 1]), 0.6);
  const pool = grid(290, 232, 7.5);
  theirs.go(AT.kill, pool, 0.9, 0.2).paint(AT.kill, plain(CELL.theirs), 0.6);
  theirs.go(KILL, (nth) => { const at = pool(nth); return { ...at, x: at.x + (rnd(nth, 6) - 0.5) * 190, y: at.y + (rnd(nth, 7) - 0.3) * 120 }; }, 0.5, 0.05).paint(KILL, plain(CELL.waited, 0.5), 0.12);
  theirs.go(BACK, pool, 0.6, 0.2).paint(BACK, plain(CELL.theirs), 0.5);
}
function kill(t) {
  const alpha = during(t, AT.kill, AT.need + 0.05), dead = t >= KILL && t < BACK, it = tape['killed-learning'];
  write(dead ? '<bad>storage server, killed</bad>' : 'storage server', 290, 104, 34, { align: 'center', bold: true, alpha });
  write('memory of the machine', 290, 880, 34, { align: 'center', bold: true, alpha });
  // What storage sends, on its way.
  draw.lineWidth = 4; draw.globalAlpha = alpha * (dead ? 0.25 : 0.7); draw.strokeStyle = dead ? COLOR.bad : COLOR.theirs; draw.setLineDash(dead ? [8, 14] : []);
  draw.beginPath(); draw.moveTo(290, 346); draw.lineTo(290, 498); draw.stroke(); draw.setLineDash([]);
  if (!dead && t > PLAY + 1.85 && t < OKS[3]) for (let nth = 0; nth < 4; nth++) { const at = (t * 1.3 + nth / 4) % 1; set(COLOR.ours, alpha * Math.sin(at * Math.PI)); draw.fillRect(280, 346 + at * 140, 20, 20); }
  if (dead) { const cross = ease((t - KILL) / 0.2) * 26; draw.strokeStyle = COLOR.bad; draw.lineWidth = 9; draw.globalAlpha = alpha; draw.beginPath(); draw.moveTo(290 - cross, 422 - cross); draw.lineTo(290 + cross, 422 + cross); draw.moveTo(290 + cross, 422 - cross); draw.lineTo(290 - cross, 422 + cross); draw.stroke(); }
  recorder(600, 60, 1260, 520, t > WAITS && t < OKS[3] ? `<ours>${FASTER} times faster than it was</ours>` : t >= OKS[3] ? '' : 'real speed', t, alpha);
  it.draw(takes(t), 630, 164, 29.5, 48, alpha);
  OKS.forEach((time, nth) => {
    const x = 600 + nth * 320, good = ease((t - time) / 0.3), y = 620;
    panel(x, y, 300, 170, alpha, `rgb(${CELL.empty.map((part, key) => mix(part, [34, 74, 48][key], good) | 0)})`, good > 0.5 ? COLOR.good : COLOR.line);
    write(`file-${nth + 1}`, x + 150, y + 60, 34, { align: 'center', color: 'soft', alpha });
    write(good > 0 ? '<good>right</good>' : t > WAITS ? 'reading' : '192 MiB', x + 150, y + 124, 46, { align: 'center', color: 'soft', alpha: alpha * (good > 0 ? 1 : 0.45) });
    pulse(x + 150, y + 85, 300, 170, (t - time) / 0.7, COLOR.good);
  });
  write('The terminal is real. The squares are a sketch of what happens meanwhile.', 600, 850, 28, { color: 'soft', alpha });
}

// 7b. Someone who can reach the pool, against a sleeping machine: recorded, on virtax as released and sealed. --------
// A search of the whole pool says nothing for over a minute: each such wait is shown in a second, and says how long it
// was. All else is at the speed it had.
ours.paint(AT.sealed, plain(CELL.empty, 0), 0.4); theirs.paint(AT.sealed, plain(CELL.empty, 0), 0.4);
const OPEN = [AT.sealed + 0.2, AT.sealed + 8.6], SHUT = [AT.sealed + 8.6, AT.sealed + 14.9], seal = {};
/** Knots [time in the recording, seconds into its part of the scene]: long waits squeezed into `into` seconds. */
function squeezed(it, into) {
  const ran = it.marks('ran'), over = it.marks('over'), knots = [[0, 0]], waits = [];
  let lost = 0;
  ran.forEach((from, nth) => {
    const to = over[nth];
    if (to - from < 2.5) return;
    const a = from + 0.3, b = to - 0.2;
    const at = a - lost;
    knots.push([a, at]); knots.push([b, at + into]); lost += b - a - into;
    waits.push({ from: at, to: at + into, seconds: to - from });
  });
  const film = (time) => { for (let k = knots.length - 1; k >= 0; k--) if (time >= knots[k][0]) { const [r, f] = knots[k], next = knots[k + 1]; return next ? f + (time - r) * (next[1] - f) / (next[0] - r) : f + (time - r); } return time; };
  const back = (at) => { for (let k = knots.length - 1; k >= 0; k--) if (at >= knots[k][1]) { const [r, f] = knots[k], next = knots[k + 1]; return next ? r + (at - f) * (next[0] - r) / (next[1] - f) : r + (at - f); } return at; };
  return { film, back, waits, long: film(it.marks('end').at(-1)) };
}
function sealedCues() {
  for (const [way, [from, to]] of [['released', OPEN], ['sealed', SHUT]]) {
    const it = tape[`sealed-${way}`], text = recordings[`sealed-${way}`].events.map(([, what]) => what).join('');
    const squeeze = squeezed(it, 0.9), lead = Math.max(0, (to - from - squeeze.long) / 2);
    seal[way] = { it, from: from + Math.min(lead, 0.3), squeeze, found: Number(text.match(/found (\d+) times/)[1]) };
    seal[way].at = (time) => seal[way].from + squeeze.film(time);
  }
  const open = seal.released, shut = seal.sealed;
  open.seen = open.at(open.it.marks('over')[0]); open.changed = open.at(open.it.marks('over')[1]); open.woke = open.at(open.it.marks('over')[2]);
  shut.seen = shut.at(shut.it.marks('over')[0]); shut.flipped = shut.at(shut.it.marks('over')[1]); shut.refused = shut.at(shut.it.marks('over')[2]);
  cue(open.seen, 'late'); cue(open.woke, 'late'); cue(shut.seen, 'answer'); cue(shut.refused, 'ok', { nth: 3 });
  say('sealed', 0.2, 4.1, '<good>Recorded</good>: someone who can read storage, while Redis sleeps.');
  say('sealed', 4.1, 8.7, `virtax: <bad>found ${open.found} times</bad>. Changed, it wakes with their change.`);
  say('sealed', 8.7, 15, `<ours>Himbernate seals it.</ours> Found ${shut.found} times, and one changed bit <good>stops the wake</good>.`);
}
function sealed(t) {
  const alpha = during(t, AT.sealed, AT.need + 0.05), open = seal.released, shut = seal.sealed, now = t < SHUT[0] ? open : shut;
  const rows = [
    ['<theirs>virtax 0.1.22</theirs>', t < open.seen ? 'searching the pool' : `<bad>found ${open.found} times</bad>`, t < open.woke ? (t > open.changed ? 'changed, checksums mended' : '') : '<bad>woke holding the change</bad>', OPEN[0]],
    ['<ours>Himbernate, sealed</ours>', t < shut.seen ? 'searching the pool' : `<good>found ${shut.found} times</good>`, t < shut.refused ? (t > shut.flipped ? 'one bit changed, checksums mended' : '') : '<good>wake refused</good>', SHUT[0]],
  ];
  rows.forEach(([who, found, woke, from], nth) => {
    const come = alpha * ease((t - from) / 0.4), y = 150 + nth * 360;
    panel(40, y, 520, 300, come, null, nth ? COLOR.ours : COLOR.theirs);
    write(who, 300, y + 70, 40, { align: 'center', bold: true, alpha: come });
    write(found, 300, y + 160, 36, { align: 'center', bold: true, color: 'soft', alpha: come });
    write(woke, 300, y + 232, 32, { align: 'center', bold: true, color: 'soft', alpha: come * (woke ? 1 : 0) });
  });
  const at = t - now.from, wait = now.squeeze.waits.find((one) => at >= one.from && at < one.to);
  const speed = wait ? `<ours>${Math.round(wait.seconds)} s of waiting, in a second</ours>` : 'real speed';
  recorder(600, 60, 1260, 760, speed, t, alpha);
  const shown = t < SHUT[0] ? during(t, OPEN[0], SHUT[0], 0.15) : during(t, SHUT[0], AT.need + 0.05, 0.15);
  now.it.draw(now.squeeze.back(Math.max(0, at)), 630, 160, 26, 40, alpha * shown);
  write(`A Redis machine of 1 GiB holds a made-up value in memory only, and sleeps. The attacker's tool is test/seal/tamper.py.`, 960, 876, 26, { align: 'center', color: 'soft', alpha });
}

// 8. What else we did to it: as many squares as times. ----------------------------------------------------------------
const EACH = 2.95, tryAt = (nth) => AT.tried + 0.5 + nth * EACH, GATHER = tryAt(5), SHAPES = [[20, 38], [8, 84], [3, 176], [3, 200], [16, 46]];
const spot = (kind, nth) => {
  const [across, pitch] = SHAPES[kind], many = facts.tried[kind][0], down = Math.ceil(many / across);
  return { x: 1420 + (nth % across - (across - 1) / 2) * pitch, y: 474 + (Math.floor(nth / across) - (down - 1) / 2) * pitch, w: pitch * 0.8, h: pitch * 0.8 };
};
const whose = [];
facts.tried.forEach(([many], kind) => { for (let nth = 0; nth < many; nth++) whose.push([kind, nth]); });
const walked = new Set(); for (let nth = 0; walked.size < facts.early; nth++) walked.add(Math.floor(rnd(nth, 21) * facts.tried[4][0]));
const nowhere = (nth) => ({ x: 1420 + (rnd(nth) - 0.5) * 900, y: 430 + (rnd(nth, 3) - 0.5) * 700, w: 2, h: 2 });
ours.go(AT.tried, (nth) => (whose[nth] ? { ...spot(whose[nth][0], whose[nth][1]) } : nowhere(nth)), 0.8, 0.3);
ours.paint(AT.tried, (nth, t) => {
  if (!whose[nth]) return [...CELL.empty, 0];
  const [kind, own] = whose[nth], at = t - tryAt(kind), many = facts.tried[kind][0];
  const seen = during(t, kind ? tryAt(kind) - 0.15 : 0, tryAt(kind + 1) - 0.15, 0.2);
  const turn = 0.35 + own / many * 1.7;
  let color = at > turn + 0.3 ? CELL.good : at > turn ? CELL.learned : CELL.empty;
  if (kind === 0 && own % 5 === 4 && at > turn + 0.12 && at < turn + 0.32) color = CELL.empty;
  if (kind === 1 && at > turn && at < turn + 0.45) color = CELL.waited;
  if (kind === 3 && at > turn && at < turn + 0.4) color = own % 2 ? CELL.learned : CELL.theirs;
  if (kind === 4 && at > turn && (at < turn + 0.3 || walked.has(own))) color = walked.has(own) ? CELL.learned : CELL.theirs;
  return [...color, seen];
}, 0.75);
// The copies step out of their machines.
theirs.go(AT.tried, (nth, t) => (nth < 9 ? { ...spot(2, nth), x: spot(2, nth).x + 42 * ease((t - tryAt(2) - 0.4 - nth * 0.15) / 0.4), y: spot(2, nth).y + 22 * ease((t - tryAt(2) - 0.4 - nth * 0.15) / 0.4) } : nowhere(nth)), 0.5, 0)
  .paint(AT.tried, (nth, t) => (nth < 9 ? [...(t > tryAt(2) + 0.8 + nth * 0.15 ? hex('#4d9a5b') : CELL.ours), during(t, tryAt(2) + 0.3, tryAt(3) - 0.15, 0.2)] : [...CELL.empty, 0]), 0.3);
const row = (kind) => 146 + kind * 164;
ours.go(GATHER, (nth) => { if (!whose[nth]) return nowhere(nth); const [kind, own] = whose[nth]; return { x: 1090 + (own % 32) * 22, y: row(kind) - 46 + Math.floor(own / 32) * 22, w: 17, h: 17 }; }, 0.8, 0.5)
  .paint(GATHER + 0.35, (nth) => (whose[nth] ? [...CELL.good, 1] : [...CELL.empty, 0]), 0.4);
facts.tried.forEach((_, nth) => cue(tryAt(nth), 'try', { nth })); cue(GATHER + 0.7, 'resolve');
say('tried', 0.4, 4.8, 'We did our best to make it hand over wrong memory.');
say('tried', GATHER - AT.tried + 0.2, 20.6, 'Every byte we wrote was compared, every time. <good>None was wrong.</good>');
function tried(t) {
  const gone = during(t, AT.tried, AT.answers + 0.05);
  facts.tried.forEach(([many, what], kind) => {
    const come = ease((t - tryAt(kind)) / 0.4), alpha = gone * come * (t < tryAt(kind + 1) || t > GATHER ? 1 : mix(1, 0.4, ease((t - tryAt(kind + 1)) / 0.4)));
    write(`${Math.round(many * out((t - tryAt(kind)) / 1.2))}`, 270, row(kind) + 12, 88, { font: 'Mono', bold: true, align: 'right', color: 'ours', alpha });
    lines(what, 36, 660).forEach((line, nth, both) => write(line, 310, row(kind) - (both.length - 1) * 22 + nth * 46, 36, { alpha }));
  });
}

// 9. The answers: one stroke is a tenth of a second. ------------------------------------------------------------------
const ROWS = facts.answers.flatMap(([title, rows], step) => rows.map(([label, slow, quick], nth) => ({ step, title: nth ? null : title, label, slow, quick, y: [[142, 254, 366], [544, 656, 768]][step][nth] })));
const STROKE = 6.3, BARS = 560, rowAt = (nth) => AT.answers + 0.5 + nth * 1.55 + (nth > 2 ? 0.5 : 0);
const bar = (key, dy) => { const all = []; ROWS.forEach((one, nth) => { for (let part = 0; part < Math.round(one[key] * 10); part++) all.push({ nth, part, x: BARS + part * STROKE, y: one.y + dy }); }); return all; };
for (const [squares, strokes, color] of [[theirs, bar('slow', 0), CELL.theirs], [ours, bar('quick', 43), CELL.learned]]) {
  squares.go(AT.answers, (nth) => { const at = strokes[nth]; return at ? { x: at.x, y: at.y, w: STROKE - 1.3, h: 36 } : { x: BARS, y: 420, w: 2, h: 2 }; }, 0.7, 0.3);
  squares.paint(AT.answers, (nth, t) => { const at = strokes[nth]; return at ? [...color, clamp((t - rowAt(at.nth) - at.part * 0.007) / 0.1)] : [...CELL.empty, 0]; }, 0.75);
}
ROWS.forEach((one, nth) => cue(rowAt(nth), 'bar', { nth, long: one.slow }));
say('answers', 0.3, 4.9, 'Seconds from waking the machine to its first right answer.');
say('answers', 5.1, 10.1, 'Each is the middle of 4 to 44 wakes, on the same server.');
function answers(t) {
  const alpha = during(t, AT.answers + 0.3, AT.credits + 0.05);
  panel(80, ROWS[2].y - 26, 1760, 106, during(t, AT.answers + 10.1, AT.answers + 18.9), null, COLOR.ours);
  ROWS.forEach((one, nth) => {
    const come = alpha * ease((t - rowAt(nth)) / 0.4);
    if (one.title) write(one.title, 90, one.y - 58, 36, { color: 'soft', alpha: come });
    write(one.label, BARS - 24, one.y + 34, 35, { align: 'right', alpha: come });
    const after = (key) => BARS + Math.round(one[key] * 10) * STROKE + 16, shown = (key) => alpha * ease((t - rowAt(nth) - one[key] * 0.07 - 0.1) / 0.3);
    write(`${one.slow.toFixed(1)} s`, after('slow'), one.y + 13, 36, { font: 'Mono', bold: true, color: 'theirs', alpha: shown('slow') });
    write(`${one.quick.toFixed(1)} s`, after('quick'), one.y + 56, 36, { font: 'Mono', bold: true, color: 'ours', alpha: shown('quick') });
    const times = one.slow / one.quick;
    write(`${times >= 10 ? times.toFixed(0) : times.toFixed(1)} times as soon`, after('quick') + 130, one.y + 56, 34, { color: 'text', alpha: alpha * ease((t - rowAt(nth) - 1.2) / 0.3) });
  });
  write(`<theirs>${facts.version}</theirs>`, 1500, 92, 34, { align: 'right', alpha }); write('<ours>Himbernate</ours>', 1830, 92, 34, { align: 'right', alpha });
}

// 10. How it is built: one page on its way. ---------------------------------------------------------------------------
const B = AT.built, HOLE = 15 * ACROSS + 24, machineAt = grid(330, 400, 13), PIECE = { x: 1640, y: 400, pitch: 42 };
const slice = 3 * 8 + 5, sliceAt = (nth) => ({ x: PIECE.x + (nth % 8 - 3.5) * PIECE.pitch, y: PIECE.y + (Math.floor(nth / 8) - 3.5) * PIECE.pitch, w: 36, h: 36 });
const STEP = { touch: B + 1.6, held: B + 2.6, told: B + 5.2, read: B + 6.6, check: B + 10.8, here: B + 12.4, note: B + 15.4, kept: B + 16.8, patches: B + 20.5, plain: B + 21.2, full: B + 24.3 };
const has = (nth, t) => (nth < 11 * ACROSS + 9 + Math.max(0, t - STEP.here) * 55 ? [...CELL.ours, 1] : learned.has(nth) ? [...CELL.learned, 1] : [...CELL.empty, 1]);
ours.go(B, machineAt, 0.9, 0.3).paint(B, (nth, t) => (nth === HOLE ? (t < STEP.touch ? [...CELL.empty, 1] : t < STEP.here ? [...CELL.waited, 0.65 + 0.35 * Math.sin(t * 7)] : [...CELL.learned, 1]) : has(nth, t)), 0.6)
  .paint(STEP.patches, (nth, t) => (nth < ALL * (t - STEP.plain) / (STEP.full - STEP.plain) ? [...CELL.theirs, 1] : [...CELL.empty, 1]), 0.4);
theirs.go(B, (nth) => (nth < 64 ? sliceAt(nth) : { x: PIECE.x, y: PIECE.y, w: 2, h: 2 }), 0.8, 0.3)
  .paint(B, (nth, t) => (nth >= 64 ? [...CELL.empty, 0] : nth === slice && t > STEP.read ? [...CELL.learned, t < STEP.check ? 1 : 0.25] : [...CELL.theirs, (t > STEP.read ? 0.35 : 0.8)]), 0.5)
  .paint(STEP.patches, (nth) => [...CELL.theirs, nth < 64 ? 0.1 : 0], 0.4);
for (const [name, kind] of [['touch', 'touch'], ['told', 'step'], ['read', 'step'], ['check', 'check'], ['here', 'here'], ['kept', 'step'], ['patches', 'off'], ['full', 'late']]) cue(STEP[name], kind);
say('built', 0.4, 5.2, 'A processor touches a missing page. The <ours>kernel module</ours> lets it sleep.');
say('built', 5.2, 10.4, 'The <ours>storage engine</ours> reads that page next: 16 KiB, where it read 1 MiB.');
say('built', 10.4, 15.3, 'Its checksum is right: the page goes in, and the processor goes on.');
say('built', 15.3, 20.5, 'The <ours>worker</ours> keeps what was touched first, for the next wake and for copies.');
say('built', 20.5, 25.6, 'Switched off, or without what it needs, virtax loads everything first, as always.');
function built(t) {
  const shown = during(t, B + 0.4, AT.tried + 0.05), off = ease((t - STEP.patches) / 0.4), alpha = shown * mix(1, 0.22, off), hole = machineAt(HOLE), from = sliceAt(slice);
  const lit = (from, to) => 0.55 + 0.45 * during(t, from, to, 0.3);
  const box = (x, y, w, h, title, made, on) => { panel(x, y, w, h, alpha, COLOR.panel, on > 0.6 ? COLOR.ours : COLOR.line); write(title, x + 28, y + 54, 38, { bold: true, alpha: alpha * mix(0.75, 1, on) }); write(made, x + w - 28, y + 54, 30, { align: 'right', color: 'soft', alpha }); };
  write('memory of the machine', 330, 190, 34, { align: 'center', bold: true, alpha: shown });
  const inKernel = lit(STEP.touch, STEP.told + 0.3), inStorage = lit(STEP.told, STEP.here), inWorker = lit(STEP.note, STEP.patches);
  box(660, 150, 420, 500, 'Kernel module', 'Zig, C', inKernel);
  box(1160, 150, 700, 500, 'Storage engine', 'Rust', inStorage);
  box(660, 690, 1200, 170, 'Worker', 'Rust', inWorker);
  // Kernel module: a processor, awake or held.
  const held = during(t, STEP.held, STEP.here, 0.25), idle = off * (t < STEP.full ? 1 : 0), state = idle > 0.5 ? ['processor waits', 'theirs'] : held > 0.5 ? ['processor sleeps', 'bad'] : ['processor runs', 'good'];
  const ground = [0, 1, 2].map((key) => mix(mix([34, 74, 48][key], [90, 34, 40][key], held), [30, 46, 76][key], idle) | 0);
  panel(700, 240, 340, 110, shown, `rgb(${ground})`, COLOR[state[1]]);
  write(state[0], 870, 307, 36, { align: 'center', bold: true, color: state[1], alpha: shown });
  write('knows which pages', 700, 420, 32, { color: 'soft', alpha }); write('are still to come', 700, 460, 32, { color: 'soft', alpha });
  write('notes what is', 700, 540, 32, { color: 'soft', alpha }); write('touched first', 700, 580, 32, { color: 'soft', alpha });
  // Storage engine: the order it brings in, and one piece of 1 MiB.
  [['1', 'what is waited for'], ['2', 'what was learned'], ['3', 'all the rest']].forEach(([place, what], nth) => {
    const on = nth === 0 ? during(t, STEP.told, STEP.here, 0.3) : 0;
    write(place, 1192, 290 + nth * 76, 40, { font: 'Mono', bold: true, color: 'ours', alpha: alpha * (0.6 + 0.4 * on) }); 
    lines(what, 30, 190).forEach((line, own, both) => write(line, 1230, 288 + nth * 76 - (both.length - 1) * 17 + own * 34, 30, { alpha: alpha * (0.65 + 0.35 * on), bold: on > 0.5 }));
  });
  write(t > STEP.read ? '<ours>16 KiB</ours> of 1 MiB' : '1 MiB', PIECE.x, 614, 32, { align: 'center', color: 'soft', alpha });
  // The touch, from the machine to the module, and on to storage.
  const travel = (start, end, a, b, color, size) => { const at = clamp((t - start) / (end - start)); if (at <= 0 || at >= 1) return; const p = ease(at), x = mix(a.x, b.x, p), y = mix(a.y, b.y, p) - Math.sin(p * Math.PI) * 46; glow(x, y, size * 3.4, color, alpha * 0.7); set(color, alpha); draw.beginPath(); draw.roundRect(x - size / 2, y - size / 2, size, size, size * 0.16); draw.fill(); };
  ring(hole.x, hole.y, (t - STEP.touch) / 0.9, COLOR.bad, 150); glow(hole.x, hole.y, 90, COLOR.bad, alpha * during(t, STEP.touch, STEP.here, 0.3) * 0.8);
  travel(STEP.touch + 0.3, STEP.held, hole, { x: 870, y: 300 }, COLOR.bad, 22);
  travel(STEP.told, STEP.read, { x: 870, y: 300 }, from, COLOR.bad, 22);
  // The page: read, checked, and put in.
  if (t >= STEP.read && t < STEP.check) { glow(from.x, from.y, 110, COLOR.ours, alpha * 0.7); }
  const gate = { x: 1296, y: 545 };
  travel(STEP.check - 1.1, STEP.check, from, gate, COLOR.ours, 36);
  const checked = during(t, STEP.check, STEP.here + 0.3, 0.2);
  if (checked > 0) { glow(gate.x, gate.y, 120, COLOR.good, checked * 0.7); set(COLOR.good, checked); draw.beginPath(); draw.arc(gate.x, gate.y, 38, 0, 7); draw.fill(); draw.strokeStyle = COLOR.back; draw.lineWidth = 8; draw.globalAlpha = checked; draw.beginPath(); draw.moveTo(gate.x - 17, gate.y + 1); draw.lineTo(gate.x - 4, gate.y + 14); draw.lineTo(gate.x + 18, gate.y - 12); draw.stroke(); }
  travel(STEP.here - 1.1, STEP.here, gate, hole, COLOR.ours, 30); ring(hole.x, hole.y, (t - STEP.here) / 0.9, COLOR.ours, 150);
  // The worker: what was learned, kept for next time.
  const kept = [...learned.keys()].slice(0, 23).concat(HOLE);
  write('starts the machine once the list of its pages is known', 860, 744, 32, { color: 'soft', alpha });
  write('keeps:', 690, 822, 32, { color: 'soft', alpha });
  kept.forEach((nth, own) => {
    const p = ease((t - STEP.note - own * 0.045) / 0.9), a = machineAt(nth), b = { x: 830 + own * 41, y: 811 };
    if (p <= 0) return;
    set(COLOR.ours, alpha * (p < 1 ? 1 : 0.95)); const size = mix(11, 32, p); draw.beginPath(); draw.roundRect(mix(a.x, b.x, p) - size / 2, mix(a.y, b.y, p) - Math.sin(p * Math.PI) * 60 - size / 2, size, size, 4); draw.fill();
  });
  write('checksum right', gate.x, gate.y + 88, 30, { align: 'center', bold: true, color: 'good', alpha: alpha * checked });
  write('Not a program on top of virtax: <ours>eight patches to virtax itself</ours>', 960, 92, 42, { align: 'center', bold: true, alpha: shown * ease((t - B - 0.6) / 0.4) });
}

// 11. What is not ours. -----------------------------------------------------------------------------------------------
const C = AT.credits;
theirs.go(C, (nth) => ({ x: 960 + (nth % 140 - 69.5) * 11.9, y: 660 + (Math.floor(nth / 140) - 3.5) * 22, w: 10, h: 19 }), 0.9, 0.3).paint(C, plain(CELL.theirs, 0.5), 0.6);
ours.go(C, (nth) => ({ x: 960 + (nth % 80 - 39.5) * 9.9, y: 640 + (Math.floor(nth / 80) - 6.5) * 12, w: 8, h: 10 }), 0.9, 0.3).paint(C, plain(CELL.ours, 0), 0.4);
cue(C + 0.4, 'step'); cue(C + 1.8, 'step'); cue(C + 3, 'step'); cue(C + 5.4, 'resolve');
function credits(t) {
  const at = t - C, alpha = during(t, C + 0.2, AT.end + 0.05), joined = ease((at - 5) / 0.8);
  write('What is not ours, and what is', 960, 110, 54, { align: 'center', bold: true, alpha });
  const block = (x, w, title, names, since) => {
    const come = alpha * ease((at - since) / 0.5), y = mix(200, 180, ease((at - since) / 0.5));
    panel(x, y, w, 230, come); write(title, x + w / 2, y + 62, 34, { align: 'center', color: 'soft', alpha: come });
    names.forEach((line, nth) => write(line, x + w / 2, y + 122 + nth * 58, 44, { align: 'center', bold: true, alpha: come }));
  };
  block(120, 820, 'Running before memory is here', ['Firecracker, QEMU,', 'Cloud Hypervisor'], 1.7);
  block(980, 820, 'Bringing first what a wake touched', ['REAP (2021)', 'FaaSnap (2022)'], 2.9);
  panel(120, 562, 1680, 196, alpha, 'rgb(28,44,74)', COLOR.theirs);
  write('<theirs>virtax</theirs>, by its team at boxd', mix(960, 470, joined), 676, 46, { align: 'center', bold: true, alpha });
  if (joined > 0) {
    panel(mix(1000, 800, joined), 584, mix(300, 970, joined), 152, alpha * joined, 'rgb(74,52,22)', COLOR.ours);
    write('<ours>Ours: both inside virtax’s kernel module,</ours>', 1285, 648, 36, { align: 'center', bold: true, alpha: alpha * ease((at - 5.5) / 0.4) });
    write('where machines and their copies share memory', 1285, 698, 36, { align: 'center', alpha: alpha * ease((at - 5.5) / 0.4) });
    for (const x of [530, 1390]) { draw.strokeStyle = COLOR.ours; draw.lineWidth = 5; draw.globalAlpha = alpha * joined; draw.beginPath(); draw.moveTo(x, 412); draw.bezierCurveTo(x, 500, 1285, 470, 1285, mix(420, 582, joined)); draw.stroke(); }
  }
  write('Ours is what is in <b>patches/</b>', 960, 850, 38, { align: 'center', alpha: alpha * ease((at - 6.4) / 0.4) });
}

// 12. The name again. -------------------------------------------------------------------------------------------------
theirs.paint(AT.end - 0.1, plain(CELL.theirs, 0), 0.4);
ours.go(AT.end, nameAt(330, 13.6), 0.9, 0.4).paint(AT.end - 0.2, named, 0.35, 0.1);
cue(AT.end + 0.7, 'name');
function end(t) {
  const at = t - AT.end;
  write('A machine does not need all its memory to answer.', 960, 580, 52, { align: 'center', bold: true, alpha: ease((at - 0.9) / 0.4) });
  write('Only what it uses first.', 960, 654, 52, { align: 'center', bold: true, color: 'ours', alpha: ease((at - 1.5) / 0.4) });
  write(facts.repo, 960, 800, 44, { font: 'Mono', align: 'center', alpha: ease((at - 2) / 0.4) });
}

// All of it. ----------------------------------------------------------------------------------------------------------
const DRAW = { name, need, race, replay, request, kill, sealed, tried, answers, built, credits, end };
async function prepare() {
  for (const [name, recording] of Object.entries(recordings)) tape[name] = await Recorded.read(recording);
  requestCues(); killCues(); sealedCues();
  // The steps were added scene by scene, but for the kill, whose times come from its recording.
  for (const squares of [ours, theirs]) { squares.places.sort((a, b) => a.at - b.at); squares.paints.sort((a, b) => a.at - b.at); }
  captions.sort((a, b) => a.from - b.from); cues.sort((a, b) => a.time - b.time);
}
/** A closer look: [from, to, x, y, how much]. */
const LOOKS = () => [[WON, WON + 1.7, RIGHT, MIDDLE - 80, 0.045], [TOUCH - 0.2, TOUCH + 1.6, 760, 620, 0.06]];
window.seek = (t) => {
  draw.setTransform(1, 0, 0, 1, 0, 0); draw.globalAlpha = 1; draw.fillStyle = COLOR.back; draw.fillRect(0, 0, 1920, 1080);
  glow(960, 420, 1250, '#2a3a5c', 0.42);
  for (const [from, to, x, y, more] of LOOKS()) { const k = 1 + more * during(t, from, to, 0.6); draw.translate(x, y); draw.scale(k, k); draw.translate(-x, -y); }
  const shake = t >= KILL && t < KILL + 0.35 ? 9 * (1 - (t - KILL) / 0.35) : 0;
  draw.translate(Math.sin(t * 97) * shake, Math.cos(t * 83) * shake);
  // Behind the squares: what holds them. In front: letters. A scene reaches a little into the next.
  const near = Object.keys(LONG).filter((one) => t >= AT[one] - 0.2 && t < AT[one] + LONG[one] + 0.6);
  const behind = near.includes('built') || near.includes('credits');
  if (behind) for (const one of near) if (one === 'built' || one === 'credits') DRAW[one](t);
  if (!near.includes('credits') || near.includes('end') || near.includes('answers')) { theirs.draw(t); ours.draw(t); }
  for (const one of near) if (one !== 'built' && one !== 'credits') DRAW[one](t);
  draw.setTransform(1, 0, 0, 1, 0, 0);
  for (const { from, to, words } of captions) {
    const alpha = during(t, from, to, 0.24);
    if (alpha <= 0) continue;
    const both = lines(words, 50, 1500);
    both.forEach((line, nth) => write(line, 960, (both.length > 1 ? 950 : 982) + nth * 64 + (1 - ease((t - from) / 0.3)) * 12, 50, { align: 'center', bold: false, alpha }));
  }
  draw.globalAlpha = 1;
  return t;
};
/** What a viewer could not read in time, or that is too wide: words of the captions, for render --check. */
window.unread = () => captions.flatMap(({ from, to, words }) => {
  const count = words.replace(/<\/?\w+>/g, '').split(/\s+/).length, need = 1 + 0.3 * count, both = lines(words, 50, 1500);
  const wide = Math.max(...both.map((line) => write(line, 0, 0, 50, { only: true })));
  return to - from < need - 0.05 || wide > 1760 || to > filmLength + 0.01 ? [`${from.toFixed(1)}: "${words}" has ${(to - from).toFixed(1)} s of ${need.toFixed(1)}, ${wide.toFixed(0)} px`] : [];
});
