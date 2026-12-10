// Writes the component catalogue into src/explainer/README.md from the types in props.ts.
// With --check, only says whether it's out of date.
import fs from 'node:fs';
import ts from 'typescript';

const here = (p) => new URL(`../src/explainer/${p}`, import.meta.url);
const source = ts.createSourceFile('props.ts', fs.readFileSync(here('props.ts'), 'utf8'), ts.ScriptTarget.ES2022, true);
const doc = (node) => {
  const d = (node.jsDoc ?? []).at(-1);
  const text = (c) => (typeof c === 'string' ? c : (c ?? []).map((x) => x.text).join('')).replace(/\s*\n\s*/g, ' ').trim();
  return {text: text(d?.comment), ...Object.fromEntries((d?.tags ?? []).map((t) => [t.tagName.text, text(t.comment)]))};
};
const cell = (s) => s.replace(/\s+/g, ' ').replaceAll('|', '\\|');
const out = [];
for (const node of source.statements) {
  if (!ts.isTypeAliasDeclaration(node) || !node.name.text.endsWith('Props')) continue;
  const name = node.name.text.slice(0, -5);
  const d = doc(node);
  out.push(`#### ${name}`, '', d.text, '');
  const members = ts.isTypeLiteralNode(node.type)
    ? node.type.members
    : source.statements.find((s) => ts.isTypeAliasDeclaration(s) && s.name.text === node.type.getText()).type.members;
  out.push('| Prop | Type | |', '|---|---|---|');
  for (const m of members) {
    out.push(`| \`${m.name.getText()}\`${m.questionToken ? '' : ' *'} | \`${cell(m.type.getText())}\` | ${cell(doc(m).text)} |`);
  }
  out.push('', '```json', JSON.stringify(JSON.parse(d.example), null, 1).replace(/\n\s*/g, ' '), '```', '', `In a still: ${d.still[0].toLowerCase()}${d.still.slice(1)}`, '');
}
const file = here('README.md');
const old = fs.readFileSync(file, 'utf8');
const fresh = old.replace(/(<!-- catalogue -->\n)[\s\S]*(<!-- \/catalogue -->)/, (_, a, b) => a + out.join('\n') + b);
if (process.argv.includes('--check')) {
  console.log(old === fresh ? 'docs: ok' : 'docs: README.md is out of date; run npm run docs');
  process.exit(old === fresh ? 0 : 1);
}
fs.writeFileSync(file, fresh);
