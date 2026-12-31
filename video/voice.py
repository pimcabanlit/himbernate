#!/usr/bin/env python3
"""The video's narrator: says the lines below, each at its moment.

    voice.py CUES.json OUT.wav MODEL_DIR [voice]

CUES.json is what `render --cues` writes. MODEL_DIR holds model.onnx and voices/NAME.bin of Kokoro-82M (by hexgrad,
Apache-2.0), an open text-to-speech model, as in https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX. It needs
`pip install kokoro-onnx`, for turning words into sounds. The voice is made by a computer and is nobody's.
"""
import json, multiprocessing, sys, wave

import numpy as np
import onnxruntime
from kokoro_onnx.tokenizer import Tokenizer

RATE = 24000
# Scene, seconds into it, words, and the second by which it must be said. A line starts later if the one before it is
# still being said, and is said a little faster if it would not fit.
LINES = [
    ("name", 0.3, "This is Himbernate.", 1.4),
    ("name", 1.5, "Big machines sleep sealed, and answer about a second after being asked.", 6.1),
    ("request", 0.4, "These are real recordings from our server. A web server sleeps, on both.", 4.9),
    ("request", 5.0, "Someone asks for one.", 6.7),
    ("request", 7.0, "One point four seconds.", 8.8),
    ("request", 11.9, "Virtax took six point six.", 14.4),
    ("kill", 0.3, "Recorded too: we kill the storage server, with most of the memory still on its way.", 5.6),
    ("kill", 5.9, "The machine waits for what it lacks.", 8.6),
    ("kill", 8.9, "Storage comes back, and carries on.", 11.7),
    ("kill", 12.0, "Every page is checked before the machine sees it.", 15.4),
    ("kill", 15.8, "No byte is wrong.", 17.6),
    ("sealed", 0.3, "Recorded too: someone who can read the storage, while Redis sleeps.", 4.0),
    ("sealed", 4.2, "On virtax, they find its data, change it, and it wakes holding their change.", 8.6),
    ("sealed", 8.8, "Himbernate seals it. Nothing is found, and one changed bit stops the wake.", 14.6),
    ("need", 0.4, "Himbernate works inside virtax, where machines share memory with their copies.", 5.2),
    ("need", 5.6, "Redis holds over two gigabytes here. One answer needs about four megabytes.", 11.3),
    ("race", 0.2, "Wake both.", 1.2),
    ("race", 2.2, "Himbernate has answered. Zero point eight seconds.", 5.8),
    ("race", 6.2, "Virtax is still loading. A wake there takes as long as bringing back all of the memory.", 13.0),
    ("race", 14.2, "Virtax: twelve point nine.", 16.4),
    ("replay", 0.3, "Again, slowly. The machine starts at once.", 3.2),
    ("replay", 3.4, "What it used first last time comes first.", 6.6),
    ("replay", 6.8, "If it touches a page that is missing, it waits for that one alone.", 11.1),
    ("replay", 11.4, "The rest comes behind, and steps aside when the machine wants a processor.", 15.9),
    ("built", 0.4, "A processor touches a missing page. Our kernel module lets it sleep.", 5.0),
    ("built", 5.3, "The storage engine reads it next: sixteen kilobytes, not a whole megabyte.", 10.3),
    ("built", 10.5, "Its checksum is right, so the page goes in, and the processor goes on.", 15.0),
    ("built", 15.4, "The worker keeps what was touched first, for the next wake, and for copies.", 20.2),
    ("built", 20.7, "Switched off, virtax loads everything first, as always.", 25.0),
    ("tried", 0.4, "We tried hard to break it. A hundred sleeps and wakes.", 4.4),
    ("tried", 4.0, "Thirty nine killed servers.", 6.3),
    ("tried", 6.5, "Nine copies, of machines only half here.", 9.2),
    ("tried", 9.4, "Virtax as released, and ours, in turns.", 12.0),
    ("tried", 12.4, "And virtax's own soak test.", 14.6),
    ("tried", 15.5, "Every byte we wrote was compared, every time. None was wrong.", 20.0),
    ("answers", 0.4, "First answers. A bigger Redis: twenty five times as soon. Postgres: six and a half.", 5.4),
    ("answers", 6.0, "On a fast disk, it is about three to six times.", 10.0),
    ("answers", 10.4, "A few web requests were still slow: one of forty four, and one of thirty after a longer idle time.", 18.7),
    ("credits", 0.5, "Starting early is not our idea, and neither is learning what comes first.", 5.4),
    ("credits", 5.2, "What we built is both, inside virtax, with memory shared between copies.", 9.9),
    ("end", 0.5, "A machine does not need all its memory to answer. Only what it uses first.", 5.4),
]
# Names the tokenizer does not say right.
SOUNDS = {"hˈɪmɪŋ": "hɪmbˈɪŋ", "vˈɜːɾæks": "vˈɜːtˌæks", "ɹᵻdiz": "ɹˈɛdɪs", "pˈoʊstɡɚz": "pˈoʊstɡɹɛs"}
# The tokenizer writes sounds as espeak does; the model learned them in the writing of misaki, its own library.
MISAKI = [("aɪ", "I"), ("aʊ", "W"), ("dʒ", "ʤ"), ("eɪ", "A"), ("tʃ", "ʧ"), ("ɔɪ", "Y"), ("əl", "ᵊl"), ("ɚ", "əɹ"), ("ɐ", "ə"), ("oʊ", "O"), ("ɜːɹ", "ɜɹ"), ("ɜː", "ɜɹ"), ("ɪə", "iə"), ("ː", ""), ("ɾ", "T")]

cues, out, model = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
FASTEST = 1.12


def ready():
    """What each process of the pool needs: the model, the voice, and what turns words into sounds."""
    global voice, session, tokenizer
    voice = np.fromfile(f"{model}/voices/{sys.argv[4] if len(sys.argv) > 4 else 'am_fenrir'}.bin", np.float32).reshape(-1, 256)
    own = onnxruntime.SessionOptions()
    own.intra_op_num_threads = 1
    session, tokenizer = onnxruntime.InferenceSession(f"{model}/model.onnx", own), Tokenizer()


def spoken(line):
    """A line's sound and speed, without the silence around it: as it is, or faster if it has to be."""
    _, start, words, end = line
    sounds = tokenizer.phonemize(words, "en-us")
    for wrong, right in [*SOUNDS.items(), *MISAKI]:
        sounds = sounds.replace(wrong, right)
    tokens = tokenizer.tokenize(sounds)
    speed = 1.0
    while True:
        said = session.run(None, {"input_ids": np.array([[0, *tokens, 0]], np.int64), "style": voice[len(tokens) - 1][None], "speed": np.array([speed], np.float32)})[0].ravel()
        loud = np.flatnonzero(np.abs(said) > 0.01)
        said = said[max(0, loud[0] - 480):loud[-1] + 1900].copy()
        if len(said) / RATE <= end - start or speed >= FASTEST:
            break
        speed = min(FASTEST, max(speed + 0.02, speed * len(said) / RATE / (end - start)))
    said[:240] *= np.linspace(0, 1, 240)
    said[-1200:] *= np.linspace(1, 0, 1200)
    return said, speed


def main():
    with multiprocessing.Pool(4, ready) as pool:
        lines = pool.map(spoken, LINES, 1)
    track, free, times = np.zeros(int(cues["length"] * RATE)), 0.0, []
    for (scene, start, words, end), (said, speed) in zip(LINES, lines):
        at, end = max(cues["scenes"][scene] + start, free + 0.12), cues["scenes"][scene] + end
        free = at + len(said) / RATE
        times.append([round(at, 2), round(free, 2), words])
        print(f"{at:6.1f} to {free:6.1f}  speed {speed:.2f}{'  TOO LONG by %.1f s' % (free - end) if free > end + 0.02 else ''}  {words}")
        first = int(at * RATE)
        track[first:first + len(said)] += said
    json.dump(times, open(out + ".json", "w"))
    with wave.open(out, "wb") as file:
        file.setnchannels(1); file.setsampwidth(2); file.setframerate(RATE)
        file.writeframes((np.clip(track, -1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    main()
