import {motion} from '../shared/theme';
import type {Cue, PropsByType, Source} from './props';

// The episode file. Everything is keyed to beats; `explainer.py sync` fills in the
// times from voice.json, so a re-recorded voice never means rewriting a scene.

type Container = 'Cluster' | 'Node' | 'Namespace';

type Base<T> = {
  /** Unique in the whole episode. */
  id: string;
  type: T;
  /** A box on the 12 x 6 grid, counted from 1. Top-level elements only. */
  place?: {col: number; row: number; w: number; h: number};
  enter: Cue;
  /** Default: the end of the scene. */
  exit?: Cue;
  /** Accent highlights. With no `until`, one lasts 2 seconds. */
  highlight?: {at: Cue; until?: Cue}[];
};

interface Holds {
  children?: ElementSpec[];
}

export type ElementSpec = {
  [T in keyof PropsByType]: Base<T> & {props: PropsByType[T]} & (T extends Container ? Holds : unknown);
}[keyof PropsByType];

export type SceneSpec = {
  id: string; // "S01"
  title: string; // from voice.json
  beats: string[]; // every included beat of the scene, in order
  start?: number; // seconds of narration time; written by sync
  duration?: number; // written by sync
  /** How top-level elements with no `place` are arranged. Default "free": each gets the whole frame. */
  layout?: 'free' | 'row' | 'grid';
  sources?: Source[];
  elements: ElementSpec[];
};

export type Episode = {
  version: 1;
  topic: string;
  title: string;
  channel: 'catdevtech';
  fps: number;
  width: 1920;
  height: 1080;
  voice: string; // voice.json, relative to the media folder
  audio: string; // the narration, likewise; written by sync ("" = silent)
  leadIn: number; // seconds before the narration starts
  tail: number; // seconds held after it ends
  scenes: SceneSpec[];
};

export type Beat = {id: string; scene: number; start: number; duration: number; included: boolean};
export type Voice = {total_s: number; beats: Beat[]};

const CUE = /^([BS]\d+)(?:(\$)|@(\d+(?:\.\d+)?)%)?([+-]\d+(?:\.\d+)?)?$/;

/** A cue in seconds of narration time. explainer.py has the same rules; examples/cues.json tests both. */
export const resolveCue = (cue: Cue, beats: Beat[], scenes: {id: string; start?: number; duration?: number}[]): number => {
  const m = CUE.exec(cue);
  if (!m) throw new Error(`"${cue}" isn't a cue`);
  const [, id, end, percent, offset] = m;
  const span = id[0] === 'B' ? beats.find((b) => b.id === id && b.included) : scenes.find((s) => s.id === id);
  if (!span) throw new Error(`cue "${cue}": there's no ${id} in the narration`);
  const start = span.start ?? 0;
  const length = span.duration ?? 0;
  return start + (end ? length : percent ? (length * Number(percent)) / 100 : 0) + Number(offset ?? 0);
};

export const episodeFrames = (e: Episode, voice: Voice | undefined): number =>
  Math.max(1, Math.round((e.leadIn + (voice?.total_s ?? 0) + e.tail) * e.fps));

/** Where a scene sits, in frames: `from` includes the crossfade over the scene before it. */
export const sceneFrames = (e: Episode, i: number, total: number) => {
  const at = (s: SceneSpec) => Math.round((e.leadIn + (s.start ?? 0)) * e.fps);
  const from = i === 0 ? 0 : Math.max(0, at(e.scenes[i]) - Math.round(motion.crossfade * e.fps));
  const to = i + 1 < e.scenes.length ? at(e.scenes[i + 1]) : total;
  return {from, length: Math.max(1, to - from)};
};
