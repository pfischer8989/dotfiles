# video: tools for Empire's Video and Explainer workflows

## Video

Music videos for Paul's songs, made on Romulus. The workflow is
`Empire/Workflows/Video.md` in the vault; these are the scripts its stages run. Not a
stow package: the stages call them at `~/dotfiles/video/`.

| Script | Stage | What it does |
|---|---|---|
| `song_map.py` | plan | tempo, beats, downbeats, sections (sketch, given or from the audio) and energy per bar → `song-map.json` |
| `shot.py keyframe` | shots | a still with FLUX 3 Klein in Phosphene (default; FLUX Kommunity licence, commercial under USD 5M), or `--engine mflux` for FLUX.2 klein **4B** (Apache-2.0) |
| `shot.py clip` | shots | a clip with Phosphene (LTX-2.5), resumable, heartbeat lines, waits ≤ 9 min per call (exit 75 = still rendering, call again) |
| `shot.py cloud` | shots | a Grok Imagine clip (xAI), or with `--provider openrouter` any OpenRouter video model (720p, no generated audio, actual cost recorded); refused if it would pass the run's cap; every call in `cloud-ledger.json` |
| `shot.py blender` | shots | a local 3D shot: renders a bpy scene script headless in Blender (EEVEE by default) to `clips/shot-NN-blender.mp4`, resumable; start from `blender/example_hall.py` |
| `shot.py status` | shots | every shot's engine, status, render time and cost |
| `cut.py sheet` | shots, edit | contact sheet JPG of the clips, or of a cut with timecodes |
| `cut.py render` | edit | renders a timeline JSON with the Remotion composition in `remotion/` |
| `cut.py mix` | mix | the song master (trimmed, faded) under the cut's picture, plus a voiceover; ffprobe summary |

Everything for a run lives in `~/.empire/video/<topic>/` on Romulus: the master copy,
`keyframes/`, `clips/`, `timeline/`, `voice/`, `cuts/`. Nothing is overwritten: a redo
moves the old file aside and every round's cut is a new file.

## Explainer

Narrated, animated-diagram episodes for the catdevtech channel, also on Romulus. The
workflow is `Empire/Workflows/Explainer.md`; `explainer.py` is what its scenes and render
stages run, and [remotion/src/explainer/README.md](remotion/src/explainer/README.md) is
what their agents read. A run's files live in `~/.empire/explainer/<topic>/`.
`forbidden-terms.txt` lists what may not appear in a disclaimer or title card. Nothing to
set up beyond the list below; `explainer.py doctor` checks it.

## Setup on Romulus (done 9 Dec 2026)

```bash
brew install node ffmpeg uv
uv tool install --python 3.13 mflux --with hf_transfer        # mflux-generate-flux2 in ~/.local/bin
uv venv --python 3.12 ~/.venvs/video
uv pip install --python ~/.venvs/video/bin/python librosa soundfile numpy pillow
(cd ~/dotfiles/video/remotion && npm install)
```

Then, by hand: install the Phosphene Mac app (phosphene.video), download LTX-2.5 in its
setup and accept the model licence there; the app must be open for the shots stage.
For Grok Imagine (optional, capped): `XAI_API_KEY=...` in `~/.empire/xai.env`, mode 600.
For OpenRouter (optional, capped): `OPENROUTER_API_KEY=...` in `~/.empire/openrouter.env`, mode 600.

Run the Python scripts with `~/.venvs/video/bin/python`.
