// node render.mjs <job.json>: {episode, publicDir, out, status, hash, concurrency}
// Renders to <out>.part.mp4, renames it at the end, and keeps <status> up to date.
import {renderMedia} from '@remotion/renderer';
import fs from 'node:fs';
import os from 'node:os';
import {open} from './open.mjs';

const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const concurrency = job.concurrency ?? Math.max(1, Math.floor(os.availableParallelism() / 2));
const part = job.out.replace(/\.mp4$/, '.part.mp4');
const t0 = Date.now();
const state = {
  state: 'rendering', pid: process.pid, started: new Date(t0).toISOString(), frames: 0, total: null, percent: 0, eta_s: null,
  elapsed_s: 0, concurrency, out: job.out, hash: job.hash, exit_code: null, error: null,
};
const save = (change = {}) => {
  Object.assign(state, change, {elapsed_s: Math.round((Date.now() - t0) / 1000)});
  fs.writeFileSync(job.status + '.tmp', JSON.stringify(state, null, 2) + '\n');
  fs.renameSync(job.status + '.tmp', job.status);
};
save();
const ticker = setInterval(save, 5000);
const fail = (error) => {
  clearInterval(ticker);
  save({state: 'failed', exit_code: 1, error: String(error?.stack ?? error)});
  process.exit(1);
};
process.on('uncaughtException', fail);
process.on('unhandledRejection', fail);
process.on('SIGTERM', () => fail('stopped'));

const {serveUrl, composition, inputProps, close} = await open(job);
state.total = composition.durationInFrames;
await renderMedia({
  serveUrl, composition, inputProps, concurrency, codec: 'h264', crf: 18, audioCodec: 'aac', audioBitrate: '192k',
  outputLocation: part, overwrite: true, logLevel: 'error',
  onProgress: ({renderedFrames, encodedFrames, progress}) => {
    state.frames = renderedFrames;
    state.percent = Math.round(progress * 1000) / 10;
    if (renderedFrames === state.total && encodedFrames <= state.total) state.state = 'encoding';
    const elapsed = (Date.now() - t0) / 1000;
    state.eta_s = progress > 0.01 ? Math.round((elapsed * (1 - progress)) / progress) : null;
  },
});
fs.renameSync(part, job.out);
clearInterval(ticker);
close();
save({state: 'done', frames: state.total, percent: 100, eta_s: 0, exit_code: 0});
process.exit(0);
