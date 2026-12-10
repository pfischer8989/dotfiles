# Explainer: animated diagrams from an episode file

For the `scenes` and `render` stages of Empire's Explainer workflow. Everything a stage
needs is here and in this repo; it doesn't need the vault.

An episode is one JSON file. It says which components are on screen and which moment of
the narration each one waits for. `explainer.py` gives it its times from `voice.json`,
checks it, draws stills of it and renders it.

    P=~/.venvs/video/bin/python
    X=~/dotfiles/video/explainer.py
    E=~/.empire/explainer/<topic>       # <topic> in lowercase with dashes

    E/voice/       voice.json and the narration it names (from the voice stage)
    E/episode/     episode.json: the file you write
    E/stills/      one PNG per scene
    E/renders/     episode-N.mp4, and each one's .status.json and .log

Both stages run on **Romulus only**. The narration WAV is over the 20 MB the runner sends
to the vault, so it stays here, on purpose: don't shrink or split it.

## What the stages do

Scenes:

    $P $X sync   --episode $E/episode/episode.json --voice $E/voice/voice.json
    $P $X check  --episode $E/episode/episode.json --script <the approved script-N.md>
    $P $X stills --episode $E/episode/episode.json --dir $E --out $E/stills
    $P $X sheet  --stills $E/stills --episode $E/episode/episode.json --out <artifacts>/contact-sheet.jpg

If `voice.json` isn't in `E/voice/`, copy it there first, next to the narration it names.
Fix every ERROR from `check` and every LAYOUT line from `stills`, and run them again.
Read each WARN and fix it or say in the report why it's fine. Then look at the stills
yourself (the list is under "What a still must pass").

Render:

    $P $X render --episode $E/episode/episode.json --dir $E --out $E/renders/episode-N.mp4 \
                 --heartbeat <run folder>/heartbeat.log
    $P $X verify --video $E/renders/episode-N.mp4 --voice $E/voice/voice.json
    $P $X sheet  --video $E/renders/episode-N.mp4 --episode $E/episode/episode.json --out <artifacts>/contact-sheet.jpg

`render` waits 9 minutes at most, so give the call a 10-minute timeout. **Exit 75 means
it's still going: run exactly the same command again** until it exits 0. It never starts a
second render and never overwrites a file; each round is the next N.

| Command | Does | Exit |
|---|---|---|
| `doctor` | checks the tools, the Remotion version, the fonts and one still | 0, 1 |
| `sync` | writes each scene's start and duration, and the audio, from voice.json | 0, 1 |
| `check` | everything in "Rules"; also type-checks the episode | 0, 1 |
| `stills` | a PNG of each scene's midpoint; `--scenes S01,S03` for some | 0, 1 |
| `sheet` | a contact sheet JPG, from stills or from a video | 0, 1 |
| `render` | the MP4; `--detach` starts it without waiting, `--force` retries a failed one | 0, 1, 75 |
| `status --dir E` | how far the newest render is | 0 |
| `verify` | size, fps, streams, length, silence; reports the loudness | 0, 1 |
| `pilot` | a short cut of `examples/pilot-ep001.json` from a full narration | 0, 1, 75 |

`npm run typecheck`, in `remotion/`, checks the library. A stage doesn't need it: `check`
type-checks the episode.

## The episode file

```json
{
  "version": 1,
  "topic": "hosted-control-planes", "title": "How Hosted Control Planes work",
  "channel": "catdevtech",
  "fps": 30, "width": 1920, "height": 1080,
  "voice": "", "audio": "",
  "leadIn": 0.6, "tail": 4.0,
  "scenes": [
    {
      "id": "S01", "title": "Hook", "beats": ["B01", "B02"],
      "elements": [
        {"id": "title", "type": "TitleCard", "enter": "B01", "props": {"title": "Hosted Control Planes"}}
      ]
    }
  ]
}
```

`sync` fills in `voice`, `audio`, and every scene's `start` and `duration`. **Never type
those yourself.** When the voice is recorded again, run `sync` again and the whole episode
follows.

A scene:

| Field | |
|---|---|
| `id` * | "S01", "S02", and so on |
| `title` * | from voice.json's `scene_title`; not shown |
| `beats` * | every included beat of the scene, in order |
| `elements` * | what's on screen |
| `sources` | `[{"publisher", "title"}]`, shown bottom left for the first 6 seconds |
| `layout` | how top-level elements without a `place` sit. "free" (default): each gets the whole frame. "row": side by side, equal widths. "grid": three to a row |

An element:

| Field | |
|---|---|
| `id` * | unique in the whole episode |
| `type` * | a component, below |
| `props` * | that component's props |
| `enter` * | a cue: when it appears |
| `exit` | a cue: when it fades out. Default: the end of the scene |
| `highlight` | `[{"at": cue, "until": cue}]`: lights up in the accent colour; 2 seconds if there's no `until` |
| `place` | `{"col", "row", "w", "h"}` on a grid of 12 columns and 6 rows, counted from 1. Top-level only |
| `children` | elements inside a Cluster, Node or Namespace |

### Cues

Every moment is a cue, tied to the narration:

| Cue | Moment |
|---|---|
| `B05` | beat B05 starts |
| `B05+1.5`, `B05-0.5` | 1.5 s after that, half a second before it |
| `B05@40%` | 40% of the way through B05 |
| `B05$`, `B05$-0.5` | B05 ends, half a second before it ends |
| `S03` | scene S03 starts |

A scene uses cues from its own beats. To land on a word, count how far into the beat's
text it comes: a word 12th of 30 is about `B05@40%`.

### A whole scene

Three beats: a cluster is named, its pods appear as they're listed, then the point lands.

```json
{
  "id": "S03", "title": "The flip", "beats": ["B06", "B07", "B08"],
  "sources": [{"publisher": "HyperShift docs", "title": "Architecture"}],
  "elements": [
    {"id": "mgmt", "type": "Cluster", "place": {"col": 1, "row": 1, "w": 8, "h": 5}, "enter": "B06",
     "props": {"label": "Management cluster", "kind": "management"},
     "children": [
       {"id": "ns", "type": "Namespace", "enter": "B06@35%", "props": {"name": "clusters-demo"}, "children": [
         {"id": "api", "type": "Pod", "enter": "B06@40%", "props": {"name": "kube-apiserver"},
          "highlight": [{"at": "B07@20%", "until": "B07@40%"}]},
         {"id": "etcd", "type": "Pod", "enter": "B06@45%", "props": {"name": "etcd"}}
       ]}
     ]},
    {"id": "hosted", "type": "Cluster", "place": {"col": 10, "row": 1, "w": 3, "h": 5}, "enter": "B07",
     "props": {"label": "Hosted cluster", "kind": "hosted"},
     "children": [{"id": "w1", "type": "Node", "enter": "B07@40%", "props": {"label": "Worker"}}]},
    {"id": "join", "type": "Link", "enter": "B07@70%",
     "props": {"from": "hosted", "to": "ns", "style": "dashed", "packets": true}},
    {"id": "point", "type": "Callout", "place": {"col": 1, "row": 6, "w": 12, "h": 1}, "enter": "B08",
     "props": {"text": "Control plane: pods. Workers: elsewhere.", "kind": "point"}}
  ]
}
```

`examples/pilot-ep001.json` has three real scenes, and `examples/gallery.json` has every
component.

### Laying a scene out

- Columns are about 120 px wide and rows about 128 px tall, with 24 px between. A Pod needs
  one row; a Cluster with a Namespace in it needs four; a Callout needs one.
- Everything has its space from the start, seen or not. Two elements may use the same
  place if the first has exited before the second enters.
- Leave two empty columns between two clusters joined by a Link with a label.
- A Link is drawn over what it crosses: put its two ends next to each other.
- While a Focus is on, the rest is dimmed and may be off screen, so don't bring in a Callout then.

## Rules

`check` enforces most of these.

- Only the components below. If the library can't do what the script asks, build the closest
  scene it can, and put a NEEDS-COMPONENT line in the report. **A stage never edits this library.**
- Every included beat is in exactly one scene. A beat left out of the narration is in none.
- On-screen text is copied from the approved script, 8 words a label at most.
- What the narrator names appears, or lights up, when they name it. No stretch over 20
  seconds without a change.
- No vendor logos, no pictures, no colours or fonts of your own.
- Never name the employer in a disclaimer, a footnote or a title card
  (`video/forbidden-terms.txt`). A source citation may.

### What a still must pass

Nothing clipped or outside the margin; no labels on top of each other; every Link ends on
its target; one accent colour; the same look as every other scene. `stills` reports most of
these as LAYOUT lines, at each scene's midpoint and near its end; look for the rest.

## Components

A star marks a required prop. A prop of type `Cue` takes a cue. `Scene` is the frame each
scene is drawn in, and `SourceTag` comes from a scene's `sources`: neither is an element.

<!-- catalogue -->
#### TitleCard

The opening card, or any full-frame title. Fills its cell.

| Prop | Type | |
|---|---|---|
| `title` * | `string` |  |
| `subtitle` | `string` |  |
| `eyebrow` | `string` | A small line above the title, e.g. a product version. |

```json
{ "id": "t1", "type": "TitleCard", "enter": "B03", "props": { "title": "Hosted Control Planes" } }
```

In a still: the title with the accent rule drawn under it.

#### Cluster

A cluster: a big labelled frame that holds Nodes, Namespaces and Pods. Fills its cell.

| Prop | Type | |
|---|---|---|
| `label` * | `string` |  |
| `kind` * | `'management' \| 'hosted' \| 'standalone' \| 'cloud'` | Border: management = accent, hosted = beige, standalone = grey, cloud = dashed grey. |
| `chip` | `string` | Text of the small chip. Default: none. |
| `flow` | `'row' \| 'column'` | How children flow. Default "row" (wrapping). |

```json
{ "id": "mgmt", "type": "Cluster", "place": { "col": 1, "row": 1, "w": 8, "h": 6 }, "enter": "B07", "props": { "label": "Management cluster", "kind": "management" }, "children": [] }
```

In a still: the finished frame, its label, and whichever children have entered.

#### Node

A machine. Holds Pods. Fills its cell, or shares its parent's space.

| Prop | Type | |
|---|---|---|
| `label` * | `string` |  |
| `role` | `string` | "control-plane", "worker", "infra", or another short word: shown as a chip. |
| `capacity` | `{used: number; label?: string}` | A bar along the bottom; used runs 0 to 1 and turns amber above 0.8. |
| `badges` | `string[]` |  |
| `flow` | `'row' \| 'column'` |  |

```json
{ "id": "n1", "type": "Node", "enter": "B05", "props": { "label": "Node 1", "role": "worker", "capacity": { "used": 0.7, "label": "pods" } } }
```

In a still: the box with its bar filled.

#### Namespace

A namespace: a dashed frame around Pods. Fills its cell, or shares its parent's space.

| Prop | Type | |
|---|---|---|
| `name` * | `string` |  |
| `flow` | `'row' \| 'column'` |  |

```json
{ "id": "ns", "type": "Namespace", "enter": "B08", "props": { "name": "clusters-demo" }, "children": [ { "id": "etcd", "type": "Pod", "enter": "B08+1", "props": { "name": "etcd" } } ] }
```

In a still: the finished dashed frame with its name on the top edge.

#### Pod

One pod.

| Prop | Type | |
|---|---|---|
| `name` * | `string` |  |
| `state` | `'pending' \| 'running' \| 'failed'` | Default "running". |
| `stateAt` | `{at: Cue; state: 'pending' \| 'running' \| 'failed'}[]` | State changes over time, in order. |
| `replicas` | `number` | Draws a stack with "×N". |
| `badges` | `string[]` | Small chips on the top edge: "PVC", a sidecar's name. |

```json
{ "id": "api", "type": "Pod", "enter": "B12+3", "props": { "name": "kube-apiserver", "replicas": 3, "badges": [ "konnectivity-server" ] } }
```

In a still: the pill with its state dot, badges and replica count.

#### ResourceCard

A Kubernetes resource as a card, or (variant "platform") a compact card for a row of choices.

| Prop | Type | |
|---|---|---|
| `kind` * | `string` | resource: the API kind, in a chip. platform: the card's title. |
| `name` | `string` | resource: the object's name. platform: the line under the title. |
| `fields` | `{k: string; v: string; highlight?: boolean; at?: Cue}[]` | `at` is when a highlighted field lights up; default: with the card. |
| `variant` | `'resource' \| 'platform'` | Default "resource". Five platform cards in a `layout: "row"` scene make a platform row. |
| `badge` | `string` |  |

```json
{ "id": "hc", "type": "ResourceCard", "enter": "B09+2", "props": { "kind": "HostedCluster", "name": "demo", "fields": [ { "k": "release", "v": "5.0", "highlight": true, "at": "B09+4" } ] } }
```

In a still: the whole card; a highlighted field has its wash once its cue has passed.

#### Operator

An operator: a ring that keeps turning and pulses what it reconciles, in order.

| Prop | Type | |
|---|---|---|
| `name` * | `string` |  |
| `reconciles` * | `string[]` | Element ids. |
| `loop` | `boolean` | Default true. |
| `loopAt` | `Cue` | When the loop starts. Default: when the operator enters. |

```json
{ "id": "cpo", "type": "Operator", "enter": "B11+6", "props": { "name": "Control Plane Operator", "reconciles": [ "api", "etcd" ] } }
```

In a still: the ring, its name, and thin dashed lines to its targets.

#### Link

An arrow between two elements. Needs no `place`.

| Prop | Type | |
|---|---|---|
| `from` * | `string` |  |
| `to` * | `string` |  |
| `label` | `string` |  |
| `style` | `'solid' \| 'dashed' \| 'reverse-tunnel'` | Default "solid". reverse-tunnel: `from` dials `to`, then traffic comes back the other way. |
| `packets` | `boolean \| number` | Dots that travel along the line; a number is seconds between them. Default false (true for reverse-tunnel). |
| `direction` | `'forward' \| 'reverse' \| 'both'` | Which way packets and arrowheads point. Default "forward". |
| `dialAt` | `Cue` | reverse-tunnel: when the dial goes out. Default: just after the line is drawn. |
| `flowAt` | `Cue` | When packets start. Default: just after the line (or the dial). |
| `labelAt` | `number` | Where the label sits along the line, 0 to 1. Default 0.5. |

```json
{ "id": "l1", "type": "Link", "enter": "B20+3", "props": { "from": "agent", "to": "api", "style": "reverse-tunnel", "label": "dials out", "dialAt": "B20+4", "flowAt": "B20@60%" } }
```

In a still: the line fully drawn. A reverse tunnel is solid once its dial has landed.

#### Compare

Two columns, revealed item by item. Fills its cell. At most 6 items a side.

| Prop | Type | |
|---|---|---|
| `left` * | `CompareSide` |  |
| `right` * | `CompareSide` |  |
| `divider` | `'vs' \| 'arrow'` | Default "vs". |
| `emphasis` | `'left' \| 'right'` | The side that gets the accent. |

```json
{ "id": "cmp", "type": "Compare", "enter": "B02", "props": { "left": { "heading": "Before", "items": [ { "text": "Machines", "at": "B02+1" } ] }, "right": { "heading": "After", "items": [ { "text": "Pods", "at": "B02+4" } ] }, "divider": "arrow", "emphasis": "right" } }
```

In a still: both headings, and the items whose cues have passed.

#### Counter

A big number that counts.

| Prop | Type | |
|---|---|---|
| `from` * | `number` |  |
| `to` * | `number` |  |
| `unit` | `string` |  |
| `label` | `string` | A small line above the number. |
| `startAt` * | `Cue` |  |
| `endAt` * | `Cue` |  |
| `format` | `'int' \| '1dp'` | Default "int". |

```json
{ "id": "n", "type": "Counter", "enter": "B25+8", "props": { "from": 0, "to": 78, "unit": "pods", "startAt": "B25+8", "endAt": "B25+9.5" } }
```

In a still: the number at that moment; its space is always the final width.

#### Steps

Ordered steps, one active at a time. Fills its cell.

| Prop | Type | |
|---|---|---|
| `items` * | `{text: string; at: Cue}[]` |  |
| `orientation` | `'horizontal' \| 'vertical'` | Default "horizontal". |

```json
{ "id": "st", "type": "Steps", "place": { "col": 1, "row": 1, "w": 12, "h": 2 }, "enter": "B15", "props": { "items": [ { "text": "ignition", "at": "B16" }, { "text": "kubelet", "at": "B16+8" }, { "text": "join", "at": "B17" } ] } }
```

In a still: past steps ticked, the active one large, later ones faint.

#### CodeBlock

Code or a command. At most 10 lines of 60 columns.

| Prop | Type | |
|---|---|---|
| `code` * | `string` |  |
| `language` | `string` | A label only; there's no syntax colouring. |
| `title` | `string` |  |
| `highlight` | `{lines: number[]; at: Cue; until?: Cue}[]` | Lines count from 1. Without `until` the highlight stays. |
| `reveal` | `'lines' \| 'type' \| 'none'` | Default "lines". |

```json
{ "id": "code", "type": "CodeBlock", "enter": "B21", "props": { "language": "bash", "code": "kubectl logs my-pod", "highlight": [ { "lines": [ 1 ], "at": "B21+2" } ] } }
```

In a still: every line whose turn has come; highlighted lines have the accent bar.

#### Callout

A short statement on a card, optionally pointing at an element.

| Prop | Type | |
|---|---|---|
| `text` * | `string` |  |
| `kind` * | `'point' \| 'warning' \| 'note'` |  |
| `anchor` | `string` | An element id to point at. With no `place`, the card sits beside it. |
| `side` | `'left' \| 'right' \| 'top' \| 'bottom'` | Which side of the anchor. Default "right". |

```json
{ "id": "c1", "type": "Callout", "enter": "B08+3", "props": { "text": "Control plane: pods. Workers: elsewhere.", "kind": "point" }, "place": { "col": 9, "row": 6, "w": 4, "h": 1 } }
```

In a still: the card, with its leader line if it has an anchor.

#### Focus

Zooms the scene onto one or more elements and dims the rest. Needs no `place`.

| Prop | Type | |
|---|---|---|
| `target` * | `string \| string[]` | An element id, or several. |
| `scale` | `number` | Default 1.6, reduced if the target wouldn't fit. |
| `dim` | `number` | Opacity of everything else. Default 0.25. |
| `until` | `Cue` | When it zooms back out. Default: the element's exit. |

```json
{ "id": "f1", "type": "Focus", "enter": "B05+6", "props": { "target": "n1", "until": "B05$" } }
```

In a still: the zoomed frame. Outside its window it draws nothing.

#### Outro

The closing summary. Fills its cell.

| Prop | Type | |
|---|---|---|
| `lines` * | `{text: string; at: Cue}[]` |  |
| `sources` | `Source[]` |  |
| `footnote` | `string` | Off unless the approved script's outro has it. |
| `wordmark` | `boolean` | "catdevtech" in plain text at the bottom. Default true. |

```json
{ "id": "out", "type": "Outro", "enter": "B32", "props": { "lines": [ { "text": "A control plane is a workload", "at": "B32+1" } ] } }
```

In a still: the lines whose cues have passed, the sources, and the wordmark.

#### SourceTag

Rendered from a scene's `sources`, bottom left; not an element you place.

| Prop | Type | |
|---|---|---|
| `publisher` * | `string` |  |
| `title` * | `string` |  |

```json
{ "publisher": "HyperShift docs", "title": "Architecture" }
```

In a still: the tag, for the scene's first 6 seconds.
<!-- /catalogue -->

## The look

All of it is in `src/shared/theme.ts`: colours, fonts, sizes, and how fast things move.
The dark blue-grays, the beige, Orbitron and Exo 2 come from catdevtech.net. The accent cyan,
the green, amber and red, and JetBrains Mono for code are **defaults** that Paul may change.
Grey text on a panel has a contrast of 6.3 to 1. The fonts are in the repo, under the SIL
Open Font License, so a render needs no internet.

## When something's wrong

- **A font didn't load:** `doctor` says which. The files are in `src/shared/fonts/`.
- **A LAYOUT line:** "overflows" or "outside the safe area": give it more columns or rows, use
  fewer children, or shorten the label. "overlaps": change a `place`, or give the first an `exit`.
- **A Link is in the wrong place:** it joins the two boxes' facing edges. Check its `from` and
  `to`, and point it at something smaller (a Pod, not its Cluster).
- **One frame by itself:**

      cd ~/dotfiles/video/remotion
      npx remotion still src/index.ts Explainer $E/stills/test.png \
          --props=$E/episode/episode.json --public-dir=$E --frame=900

- **A render is slow or died:** `status --dir E`, and the `.log` beside the MP4. After a
  failure, `render --force` tries again.

## Changing the library

For Paul and Opus, not for a stage. A component's props are types in `props.ts`, its drawing
is a file in `components/`, and `Scene.tsx` lists it. `npm run docs` rewrites the catalogue
above, and `npm test` checks everything. If a script author would notice the change, update
the script stage's list in the vault's `Workflows/Explainer.md` too.
