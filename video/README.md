# The video

Drawn from code and from recordings of our server. Nobody else's music, pictures or footage is in it.

| File | What it does |
|---|---|
| `record.py` | Records a terminal on the server: what it showed, and when |
| `keep` | Puts the recordings from a job's log in `recordings/all.js` |
| `facts.js` | Every number shown, with its place in `docs/results.md` |
| `tools.js`, `scenes.js`, `page.html` | Draw the picture of any second. Open `page.html#play` to see it run, without sound |
| `render` | Makes the mp4: 1920x1080, 60 pictures a second, BT.709 |
| `sound.py` | Makes the music and effects from the times that `render --cues` writes |

```sh
cd video && npm ci
./render --check                              # can every caption be read in its time?
./render --cues cues.json
python3 sound.py cues.json himbernate.wav     # beside the mp4, so that render puts it in
./render himbernate.mp4
```

What is real and what is drawn: the terminals show what ours said, at the speed it had unless the picture says otherwise. The squares are a sketch of a machine's memory, moved by measured times. In the scene of the kill the recording does not say when storage was back, so there the squares have no clock.
