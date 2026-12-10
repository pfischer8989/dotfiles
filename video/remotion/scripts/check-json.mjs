// node check-json.mjs <episode.json>...: type-checks episodes against src/explainer/episode.ts,
// so an unknown component, prop or value is an error that names the line.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import ts from 'typescript';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const src = path.join(root, 'src/explainer');
const {options} = ts.parseJsonConfigFileContent(ts.readConfigFile(path.join(root, 'tsconfig.json'), ts.sys.readFile).config, ts.sys, root);
// Each file becomes typed constants in a module that exists only here: the whole episode,
// for its shape, and then every element by itself against its own component. (Against the
// whole union, TypeScript lets one component have another's props.)
const every = (list) => (list ?? []).flatMap((e) => [e, ...every(e.children)]);
const files = new Map(
  process.argv.slice(2).map((file, i) => {
    const episode = JSON.parse(fs.readFileSync(file, 'utf8'));
    const lines = ["import type {ElementSpec, Episode} from './episode';", `export const e: Episode =\n${JSON.stringify(episode, null, 2)};`];
    every((episode.scenes ?? []).flatMap((s) => s.elements ?? [])).forEach(({children, ...e}, n) =>
      lines.push(`export const e${n}: Extract<ElementSpec, {type: ${JSON.stringify(e.type)}}> =\n${JSON.stringify(e, null, 2)};`));
    return [path.join(src, `__check${i}.ts`), {file, text: lines.join('\n')}];
  }),
);
const host = ts.createCompilerHost(options);
const {getSourceFile, fileExists, readFile} = host;
host.fileExists = (f) => files.has(f) || fileExists(f);
host.readFile = (f) => files.get(f)?.text ?? readFile(f);
host.getSourceFile = (f, v, ...rest) => (files.has(f) ? ts.createSourceFile(f, files.get(f).text, v, true) : getSourceFile(f, v, ...rest));
const program = ts.createProgram([...files.keys()], options, host);
const said = new Set();
for (const [name, {file}] of files) {
  for (const d of ts.getPreEmitDiagnostics(program, program.getSourceFile(name))) {
    // Which element it's in: the ids are the only landmark an episode's author knows.
    const ids = d.file ? [...d.file.text.slice(0, d.start).matchAll(/"id": "([^"]+)"/g)] : [];
    said.add(`${file}: near "${ids.at(-1)?.[1] ?? '?'}": ${ts.flattenDiagnosticMessageText(d.messageText, ' ')}`);
  }
}
for (const line of said) console.log(line);
process.exit(said.size ? 1 : 0);
