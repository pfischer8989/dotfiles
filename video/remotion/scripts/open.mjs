// Bundles the project and picks the Explainer composition for an episode.
import {bundle} from '@remotion/bundler';
import {selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

export const open = async ({episode, publicDir, auditing = false}) => {
  const inputProps = {...JSON.parse(fs.readFileSync(episode, 'utf8')), auditing};
  const serveUrl = await bundle({
    entryPoint: path.join(root, 'src/index.ts'),
    publicDir,
    // The media folder holds the renders too: link to it rather than copy it.
    symlinkPublicDir: true,
    onProgress: () => undefined,
  });
  const composition = await selectComposition({serveUrl, id: 'Explainer', inputProps, logLevel: 'error'});
  return {serveUrl, composition, inputProps, close: () => fs.rmSync(serveUrl, {recursive: true, force: true})};
};
