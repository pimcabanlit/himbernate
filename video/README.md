# The video

Drawn from code and from recordings of our server. Nobody else's music, pictures or footage is in it. The narrator is a computer's voice: `am_fenrir` of [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad (Apache-2.0).

| File | What it does |
|---|---|
| `record.py` | Records a terminal on the server: what it showed, and when |
| `keep` | Puts the recordings from a job's log in `recordings/all.js`, and each in a `.cast` file of its own |
| `recordings/*.cast` | The recordings as they are, unedited: `asciinema play video/recordings/request-learning.cast` |
| `record.py sealed WAY` | The attack on a sleeping machine (`sealed-released`, `sealed-sealed`): a wait of more than 2.5 s, a search of the whole pool, is shown in under a second, and the window says how long it was; the rest plays twice as fast, and the window says so |
| `facts.js` | Every number shown, with its place in `docs/results.md` |
| `tools.js`, `scenes.js`, `page.html` | Draw the picture of any second. Open `page.html#play` to see it run, without sound |
| `render` | Makes the mp4: 1920x1080, 60 pictures a second, BT.709 |
| `voice.py` | The narrator's lines, and says each at its moment |
| `sound.py` | Makes the music and effects from the times that `render --cues` writes, and puts the narrator over them |

```sh
cd video && npm ci
./render --check                              # can every caption be read in its time?
./render --cues cues.json
python3 voice.py cues.json voice.wav MODEL_DIR # needs the model and `pip install kokoro-onnx`; see the file
python3 sound.py cues.json himbernate.wav voice.wav # beside the mp4, so that render puts it in
./render himbernate.mp4
```

What is real and what is drawn: a window that says **REAL RECORDING FROM OUR SERVER** shows every letter our server's terminal showed, in its colours, at the speed it had unless the window says otherwise. The commands ran there; only the typing of them is scripted. The window's frame is ours. The squares are a sketch of a machine's memory, moved by measured times. In the scene of the kill the recording does not say when storage was back, so there the squares have no clock.
