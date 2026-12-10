# Empire video: the Remotion compositions

Two share this project: `MusicVideo`, below, and `Explainer`, which has
[its own README](src/explainer/README.md).

## MusicVideo

One composition, `MusicVideo`, that lays a music video's shots on a timeline. It is
the same for every run: a run's edit is a timeline JSON, not code. Render it with
`../cut.py render`, which runs

    npx remotion render src/index.ts MusicVideo <out.mp4> --props=<timeline.json> --public-dir=<video folder>

so every file in the timeline is relative to the run's video folder
(`~/.empire/video/<topic>/`). Setup once on Romulus: `npm install` here.

## Timeline JSON

```json
{
  "fps": 24, "width": 1920, "height": 1080,
  "shots": [
    {"shot": 1, "file": "clips/shot-01.mp4", "start": 0.0,  "duration": 4.62},
    {"shot": 2, "file": "clips/shot-02.mp4", "start": 4.62, "duration": 4.61, "trimStart": 0.3,
     "transition": "dissolve", "transitionSeconds": 0.5}
  ],
  "titles": [{"text": "DRIFT", "start": 1.0, "duration": 3.0, "position": "center"}],
  "audio": null
}
```

- Times are seconds on the cut. Put cuts on beats: `start` values come from the song
  map's beats and downbeats minus the section's start.
- A dissolve fades the shot in over the one before it; overlap the shots by
  `transitionSeconds` for a true cross-dissolve.
- Clip audio is always muted (LTX makes its own sound). `audio` can put the song under
  a preview (`{"file": "song.wav", "songStart": 62.3}`); the final music bed is done by
  `../cut.py mix`.
- `npm run studio` opens Remotion Studio for a look by hand (pass the same public dir).
