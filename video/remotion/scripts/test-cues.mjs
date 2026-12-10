// The cue rules in episode.ts against examples/cues.json (explainer.py tests its own copy there too).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import ts from 'typescript';

const here = (p) => new URL(`../${p}`, import.meta.url);
const code = ts.transpileModule(fs.readFileSync(here('src/explainer/episode.ts'), 'utf8'), {
  compilerOptions: {module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022},
}).outputText.replace(/^import .*$/gm, '');
const {resolveCue} = await import('data:text/javascript,' + encodeURIComponent(code));
const {voice, scenes, cues, errors} = JSON.parse(fs.readFileSync(here('examples/cues.json'), 'utf8'));
for (const [cue, want] of Object.entries(cues)) assert.ok(Math.abs(resolveCue(cue, voice.beats, scenes) - want) < 1e-6, `${cue}: ${resolveCue(cue, voice.beats, scenes)}, not ${want}`);
for (const cue of errors) assert.throws(() => resolveCue(cue, voice.beats, scenes), undefined, `${cue} should be an error`);
console.log(`cues: ${Object.keys(cues).length + errors.length} ok`);
