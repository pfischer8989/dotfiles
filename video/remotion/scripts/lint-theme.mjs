// Colours and font names belong in src/shared/theme.ts and nowhere else in the Explainer.
import fs from 'node:fs';
import path from 'node:path';

const dir = new URL('../src/explainer/', import.meta.url).pathname;
let bad = 0;
for (const f of fs.readdirSync(dir, {recursive: true})) {
  if (!/\.tsx?$/.test(f)) continue;
  fs.readFileSync(path.join(dir, f), 'utf8').split('\n').forEach((line, i) => {
    if (/['"`]#[0-9a-f]{3,8}\b|rgba?\(|Orbitron|Exo 2|JetBrains/i.test(line)) {
      bad++;
      console.log(`src/explainer/${f}:${i + 1}: ${line.trim()}`);
    }
  });
}
console.log(bad ? `${bad} value(s) that belong in src/shared/theme.ts` : 'theme: ok');
process.exit(bad ? 1 : 0);
