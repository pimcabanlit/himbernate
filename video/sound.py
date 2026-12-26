#!/usr/bin/env python3
"""Makes the video's music and effects, from nothing but arithmetic, so that nobody else's work is in it.

    sound.py CUES.json OUT.wav [music|effects|VOICE.wav]

CUES.json is what `render --cues` wrote. Both parts unless one is said; with the narrator that voice.py made, he is put
over them, and they step back while he speaks.

The music is one chord a bar, at 92 beats a minute, and grows and falls with the scenes; the effects sit on the cues.
It is brought to -14 LUFS (-16 with the narrator) with a true peak of at most -1.5 dB by ffmpeg, which then measures it again.
"""
import json, os, re, subprocess, sys, wave
import numpy as np

RATE = 48000
plan = json.load(open(sys.argv[1]))
out, only = sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None
at, cues, SIZE = plan["scenes"], plan["cues"], int(plan["length"] * RATE)
random = np.random.default_rng(7)
clock = np.arange(SIZE) / RATE


def seconds(long):
    return np.arange(int(long * RATE)) / RATE


def note(name):
    """Hertz of a note such as D3 or F#4."""
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0]] + name.count("#") - name.count("b")
    return 440 * 2 ** ((step - 9) / 12 + int(name[-1]) - 4)


def low(signal, cut):
    """Takes away what is above `cut` Hz, softly."""
    size = len(signal)
    parts = np.fft.rfft(signal, 2 * size)
    return np.fft.irfft(parts / np.sqrt(1 + (np.fft.rfftfreq(2 * size, 1 / RATE) / cut) ** 6), 2 * size)[:size]


def high(signal, cut):
    return signal - low(signal, cut)


def put(track, signal, time, loud=1.0, side=0.0):
    """Lays `signal` on the two-sided `track` from `time`; `side` is -1 for left to 1 for right."""
    begin = int(time * RATE)
    if begin < 0:  # What would be heard before the video starts is not.
        signal, begin = signal[-begin:], 0
    signal = signal[: max(0, SIZE - begin)]
    for ear, share in enumerate((np.cos((side + 1) * np.pi / 4), np.sin((side + 1) * np.pi / 4))):
        track[ear, begin : begin + len(signal)] += signal * loud * share * 1.414


def fall(t, attack, half):
    return np.minimum(1, t / attack) * 0.5 ** (np.maximum(0, t - attack) / half)


def bell(hertz, long=2.2, half=0.28, bright=1.0):
    t = seconds(long)
    return sum(share * np.sin(2 * np.pi * hertz * times * t) * fall(t, 0.003, half / (1 + nth * 0.7))
               for nth, (times, share) in enumerate(((1, 1), (2, 0.35 * bright), (3.01, 0.16 * bright), (5.4, 0.06 * bright))))


def wide(signal, delay=0.23, back=0.34, times=5):
    """Echoes from side to side, and a short room."""
    room_t = seconds(1.6)
    size = signal.shape[1] + len(room_t)
    wet = np.zeros_like(signal)
    for ear in (0, 1):
        room = low(random.standard_normal(len(room_t)) * 0.5 ** (room_t / 0.24), 4200)
        room /= np.sqrt(np.sum(room**2))
        wet[ear] = np.fft.irfft(np.fft.rfft(signal[ear], 2 * size) * np.fft.rfft(room, 2 * size), 2 * size)[: signal.shape[1]]
    for nth in range(1, times + 1):
        shift = int(delay * nth * RATE)
        for ear in (0, 1):
            wet[ear, shift:] += signal[(ear + nth) % 2, :-shift] * back**nth
    return signal + wet * 0.3


def between(points):
    """How loud, over the whole video, from (second, loudness) pairs."""
    return np.interp(clock, *zip(*sorted(points)))


def of(kind):
    return [cue for cue in cues if cue["kind"] == kind]


# The music. ------------------------------------------------------------------------------------------------------------
BEAT = 60 / 92
BAR = 4 * BEAT
CHORDS = [("D2", "A3", "D4", "F4", "A4"), ("Bb1", "Bb3", "D4", "F4", "A4"), ("F2", "A3", "C4", "F4", "G4"), ("C2", "G3", "C4", "E4", "G4")]
HAPPY = [("D2", "A3", "D4", "F#4", "A4"), ("G1", "B3", "D4", "F#4", "A4"), ("B1", "A3", "D4", "F#4", "B4"), ("A1", "A3", "C#4", "E4", "A4")]
kills, backs = of("kill")[0]["time"], [cue["time"] for cue in of("back")]
back = min(time for time in backs if time > kills)
won = min(cue["time"] for cue in of("resolve"))


def music():
    pad, pluck, beat, bass = (np.zeros((2, SIZE)) for _ in range(4))
    bars = int(plan["length"] / BAR) + 1
    for nth in range(bars):
        begin = nth * BAR
        chord = (HAPPY if begin > won - BAR / 2 else CHORDS)[nth % 4]
        t = seconds(BAR + 1.2)
        shape = np.minimum(1, t / 0.9) * np.minimum(1, np.maximum(0, (BAR + 1.2 - t) / 1.2))
        for voice, name in enumerate(chord[1:]):
            for ear, off in ((-0.8, 0.997), (0.8, 1.003)):
                hertz = note(name) * off
                saw = sum(np.sin(2 * np.pi * hertz * part * t + voice) / part**1.35 for part in range(1, 10))
                put(pad, saw * shape, begin, 0.05, ear)
        hertz = note(chord[0])
        for half in range(8):
            long = seconds(BEAT / 2)
            tone = np.sin(2 * np.pi * hertz * long) + 0.3 * np.sin(4 * np.pi * hertz * long)
            put(bass, tone * fall(long, 0.008, 0.16) * np.minimum(1, (BEAT / 2 - long) / 0.02), begin + half * BEAT / 2, 0.2 if half % 2 == 0 else 0.12)
        for step in range(16):
            name = chord[1 + (step * 3 + nth) % 4]
            put(pluck, bell(note(name) * 2, 0.9, 0.11, 1.5), begin + step * BEAT / 4, 0.05 * (1.35 if step % 4 == 0 else 0.8 + 0.2 * random.random()), np.sin(step * 1.9) * 0.6)
        for step in range(4):
            t = seconds(0.32)
            put(beat, np.sin(2 * np.pi * (48 * t + 5.2 * (1 - np.exp(-t * 34)))) * fall(t, 0.002, 0.075), begin + step * BEAT, 0.34)
            t = seconds(0.06)
            put(beat, high(random.standard_normal(len(t)), 7000) * fall(t, 0.001, 0.014), begin + (step + 0.5) * BEAT, 0.13, 0.25)
    s = at
    # How much of each part a scene has. The kill silences all of it until storage is back.
    pads = [(0, 0), (0.8, 0.9), (s["request"], 0.75), (s["need"], 0.8), (s["built"], 0.75), (s["tried"], 0.8), (won, 1.1), (s["end"], 1.1), (plan["length"] - 3, 1.0), (plan["length"] - 0.2, 0)]
    plucks = [(0, 0), (0.6, 0.8), (s["request"], 0.55), (s["request"] + 5, 0.85), (s["kill"], 0.45), (s["need"], 0.5), (s["race"], 0.6), (s["race"] + 2, 1), (s["replay"], 0.25), (s["built"], 0.7),
              (s["tried"], 0.6), (won, 1.1), (s["answers"], 0.9), (s["credits"], 0.8), (s["end"], 0.9), (plan["length"] - 2.6, 0.5), (plan["length"] - 1.2, 0)]
    beats = [(0, 0), (s["request"] + 5.1, 0), (s["request"] + 5.4, 0.8), (s["kill"], 0.5), (s["kill"] + 0.1, 0), (s["race"] + 1.2, 0), (s["race"] + 1.4, 1), (s["replay"] - 0.2, 1), (s["replay"] + 0.2, 0),
             (s["built"], 0), (s["built"] + 0.5, 0.65), (s["tried"] + 0.5, 0.75), (won - 0.3, 0.9), (won, 0.5), (s["answers"], 1), (s["credits"], 0.4), (s["end"], 0), (plan["length"], 0)]
    basses = [(0, 0), (0.6, 0.7), (s["request"], 0.6), (s["race"], 0.8), (s["replay"], 0.5), (s["built"], 0.6), (s["tried"], 0.8), (won, 1), (s["end"], 0.7), (plan["length"] - 2, 0)]
    gate = between([(0, 1), (kills, 1), (kills + 0.03, 0.0), (back, 0.0), (back + 2.5, 1), (plan["length"], 1)])
    all_of = sum(part * between(points) for part, points in ((pad, pads), (pluck, plucks), (beat, beats), (bass, basses)))
    return wide(all_of * gate)


# The effects. ----------------------------------------------------------------------------------------------------------
def effects():
    track = np.zeros((2, SIZE))
    # The machines breathe while they sleep.
    t = seconds(5)
    put(track, low(random.standard_normal(len(t)), 420) * (0.5 + 0.5 * np.sin(1.5 * t - 1.2)) ** 2 * np.minimum(1, (5 - t) / 1.5), at["request"] + 0.3, 0.35)

    def thud(time, loud, deep=46, half=0.16):
        t = seconds(1.4)
        put(track, np.sin(2 * np.pi * (deep * t + 4 * (1 - np.exp(-t * 20)))) * fall(t, 0.002, half), time, loud)

    def wind(time, long, loud, up=True):
        t = seconds(long)
        noise, rise = random.standard_normal(len(t)), (t / long if up else 1 - t / long)
        put(track, (low(noise, 900) * (1 - rise) + high(low(noise, 5200), 1200) * rise * 0.6) * np.sin(np.pi * np.clip(t / long, 0, 1)) ** 2, time, loud)

    scale = [note(name) for name in ("D4", "F4", "G4", "A4", "C5", "D5", "F5", "G5", "A5", "C6")]
    for cue in cues:
        time, kind = cue["time"], cue["kind"]
        if kind == "request":
            put(track, bell(note("A5"), 1.4, 0.12), time, 0.16, -0.5); put(track, bell(note("D6"), 1.4, 0.12), time + 0.11, 0.14, -0.2)
        elif kind == "wait":
            thud(time, 0.35, 55)
        elif kind == "name":
            wind(time - 0.8, 1.2, 0.5); thud(time + 0.2, 0.5, 40, 0.3)
            for nth, name in enumerate(("D4", "A4", "D5", "F5")): put(track, bell(note(name), 3, 0.6), time + 0.2 + nth * 0.06, 0.12, nth * 0.4 - 0.6)
        elif kind == "pick":
            for nth in (0, 1): put(track, bell(note(("A5", "E6")[nth]), 1.6, 0.18), time + nth * 0.12, 0.12, 0.6 - nth * 1.0)
        elif kind == "go":
            thud(time, 0.6)
        elif kind == "answer":
            for nth, name in enumerate(("D5", "A5", "D6")): put(track, bell(note(name), 2.6, 0.42), time + nth * 0.055, 0.2, 0.45)
            thud(time, 0.3, 60)
        elif kind == "late":
            for nth, name in enumerate(("A3", "D4")): put(track, bell(note(name), 2, 0.3, 0.5), time + nth * 0.07, 0.17, -0.45)
        elif kind == "tick":
            put(track, bell(scale[cue["nth"] % len(scale)] * 2, 0.6, 0.06), time, 0.06, (cue["nth"] % 5 - 2) * 0.3)
        elif kind == "runs":
            put(track, bell(note("D4"), 1.4, 0.2), time, 0.16); thud(time, 0.3, 60)
        elif kind == "touch":
            put(track, bell(note("Eb5"), 1, 0.12) + bell(note("E5"), 1, 0.12), time, 0.1); thud(time, 0.3, 60)
        elif kind in ("here", "check"):
            put(track, bell(note("A5"), 1.4, 0.18), time, 0.13); put(track, bell(note("D6"), 1.4, 0.18), time + 0.08, 0.12)
        elif kind == "kill":
            t = seconds(1.1)
            put(track, low(random.standard_normal(len(t)), 2600) * fall(t, 0.001, 0.09), time, 0.8); thud(time, 1.0, 34, 0.34)
            t = seconds(1.6)
            put(track, np.sin(2 * np.pi * np.cumsum(300 * 0.5 ** (t / 0.35) + 30) / RATE) * fall(t, 0.01, 0.4), time, 0.24)
        elif kind == "back":
            wind(time - 0.4, 1.1, 0.4)
        elif kind == "ok":
            put(track, bell(note(("D5", "F5", "A5", "D6")[cue["nth"]]), 1.8, 0.24), time, 0.2, cue["nth"] * 0.4 - 0.6)
        elif kind == "try":
            put(track, bell(scale[cue["nth"] + 1], 1.6, 0.2), time, 0.15, 0.4); thud(time, 0.35, 52)
        elif kind == "resolve":
            for nth, name in enumerate(("D4", "F#4", "A4", "D5", "F#5")): put(track, bell(note(name), 3.4, 0.7), time + nth * 0.05, 0.13, nth * 0.35 - 0.7)
        elif kind == "bar":
            long = min(1.3, cue["long"] * 0.07 + 0.1)
            t = seconds(long)
            put(track, np.sin(2 * np.pi * np.cumsum(180 + 240 * t / 1.3) / RATE) * np.sin(np.pi * t / long) ** 0.5, time, 0.05, -0.2)
            put(track, bell(scale[cue["nth"] + 2], 1.4, 0.18), time + 0.12, 0.12, 0.3)
        elif kind == "off":
            for nth, name in enumerate(("A4", "D4")): put(track, bell(note(name), 1.4, 0.2, 0.5), time + nth * 0.09, 0.13)
        elif kind == "step":
            put(track, bell(note("A4"), 1.2, 0.15), time, 0.13)
    return wide(track, 0.19, 0.25, 3)


def narrator(file):
    """The narrator's voice, evened out a little, and how much he speaks at each moment, 0 to 1, from just before to just after."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", file, "-af", "highpass=f=70,acompressor=threshold=0.09:ratio=2.5:attack=8:release=160,aresample=48000:resampler=swr", "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    voice = np.zeros(SIZE)
    said = np.frombuffer(raw, "<f4")[:SIZE]
    voice[:len(said)] = said
    step = RATE // 100
    loud = np.abs(voice[:SIZE // step * step]).reshape(-1, step).max(axis=1) > 0.012
    near = np.convolve(loud, np.ones(61), "same") > 0  # 0.3 s either way
    soft = np.convolve(np.pad(near.astype(float), 15, "edge"), np.hanning(33)[1:-1] / np.hanning(33).sum(), "valid")
    return voice / np.sqrt(np.mean(voice[np.abs(voice) > 0.02] ** 2)), np.interp(np.arange(SIZE), np.arange(len(soft)) * step, soft)


sound = (0 if only == "effects" else music() * 0.8) + (0 if only == "music" else effects())
if only and only.endswith(".wav"):
    voice, speaks = narrator(only)
    under = sound / np.sqrt(np.mean(sound**2))
    sound = under * (1 - 0.72 * speaks) * 0.55 + voice * 1.0
sound = np.tanh(sound / np.max(np.abs(sound)) * 1.25)
sound *= 0.7 / np.max(np.abs(sound))
raw = out + ".raw.wav"
with wave.open(raw, "wb") as file:
    file.setnchannels(2); file.setsampwidth(3); file.setframerate(RATE)
    whole = (sound.T.reshape(-1) * (2**23 - 1)).astype("<i4")
    file.writeframes(whole.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())


def level(more, *args):
    """Runs loudnorm and answers what it measured."""
    said = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y", "-i", raw, "-af", f"loudnorm=I={-16 if only and only.endswith('.wav') else -14}:TP=-1.5:LRA=11{more}:print_format=json", *args], capture_output=True, text=True, check=True).stderr
    return json.loads(re.search(r"\{[^{}]*\}\s*$", said)[0])


first = level("", "-f", "null", "-")
level(":linear=true" + "".join(f":measured_{to}={first['input_' + key]}" for to, key in (("I", "i"), ("TP", "tp"), ("LRA", "lra"), ("thresh", "thresh"))) + f":offset={first['target_offset']}",
      "-ar", str(RATE), "-c:a", "pcm_s24le", out)
os.unlink(raw)
said = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", out, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
print(out + ":", *re.findall(r"(I:\s+-?[\d.]+ LUFS|LRA:\s+[\d.]+ LU|Peak:\s+-?[\d.]+ dBFS)", said[said.rindex("Summary"):]))
