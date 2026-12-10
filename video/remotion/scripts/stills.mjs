// node stills.mjs <job.json>: {episode, publicDir, frames: [{frame, out}]}
// One bundle, many stills. A frame with no `out` is only looked at for layout problems.
// Lines the page logs as "[explainer] ..." are printed once each.
import {openBrowser, renderStill} from '@remotion/renderer';
import fs from 'node:fs';
import {open} from './open.mjs';

const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const {serveUrl, composition, inputProps, close} = await open({...job, auditing: true});
const browser = await openBrowser('chrome', {logLevel: 'error'});
const said = new Set();
const onBrowserLog = ({text}) => {
  const line = text.trim();
  if (line.startsWith('[explainer]') && !said.has(line)) {
    said.add(line);
    console.log(line.replace('[explainer] ', ''));
  }
};
try {
  for (const {frame, out} of job.frames) {
    await renderStill({
      serveUrl, composition, inputProps, onBrowserLog, puppeteerInstance: browser, logLevel: 'error', overwrite: true,
      frame: Math.max(0, Math.min(composition.durationInFrames - 1, frame)),
      output: out ?? undefined,
    });
    if (out) console.log(`STILL ${out}`);
  }
} finally {
  await browser.close({silent: true});
  close();
}
