// What every component shares: the scene's clock, highlights, and text styles.
import {createContext, useContext} from 'react';
import {Easing, interpolate, interpolateColors} from 'remotion';
import {color, font, motion, size, tracking} from '../shared/theme';
import type {ElementSpec} from './episode';
import type {Cue} from './props';

export type Rect = {x: number; y: number; w: number; h: number};

export type SceneClock = {
  frame: number; // in the scene
  fps: number;
  cue: (c: Cue) => number; // a cue as a frame in the scene
  rects: Record<string, Rect>; // every element's box, before any zoom
  shown: (id: string) => number; // an element's own opacity, 0 to 1
  lit: (id: string) => number; // an element's highlight, 0 to 1
  dim: (id: string) => number; // what Focus leaves of it, 1 = untouched
};

export const SceneContext = createContext<SceneClock | null>(null);

export const useScene = (): SceneClock => {
  const s = useContext(SceneContext);
  if (!s) throw new Error('a component is outside its Scene');
  return s;
};

export const easeOut = Easing.out(Easing.cubic);
export const easeInOut = Easing.inOut(Easing.cubic);

/** 0 to 1 over `seconds`, starting at frame `from`. */
export const ramp = (frame: number, from: number, seconds: number, fps: number, easing = easeOut): number =>
  interpolate(frame, [from, from + Math.max(1, seconds * fps)], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing,
  });

/** Up over the ramp, held, then down again. */
export const pulse = (frame: number, at: number, until: number, seconds: number, fps: number): number =>
  Math.min(ramp(frame, at, seconds, fps), 1 - ramp(frame, until, seconds, fps));

export const mix = (t: number, a: string, b: string): string => interpolateColors(t, [0, 1], [a, b]);

export type Part<T extends ElementSpec['type']> = {
  id: string;
  props: Extract<ElementSpec, {type: T}>['props'];
  start: number; // the frame it enters on
  children?: React.ReactNode;
};

type Style = React.CSSProperties;

export const heading = (px: number = size.heading): Style => ({
  fontFamily: font.heading,
  fontWeight: 700,
  fontSize: px,
  lineHeight: 1.2,
  letterSpacing: tracking.heading,
  textTransform: 'uppercase',
  color: color.text,
});

export const body = (px: number = size.label, weight = 500): Style => ({
  fontFamily: font.body,
  fontWeight: weight,
  fontSize: px,
  lineHeight: 1.25,
  letterSpacing: tracking.body,
  color: color.text,
});

export const mono = (px: number = size.code): Style => ({
  fontFamily: font.mono,
  fontWeight: 400,
  fontSize: px,
  lineHeight: 1.45,
  fontVariantLigatures: 'none',
  color: color.text,
});

export const fadeUp = (p: number): Style => ({
  opacity: p,
  transform: `translateY(${(1 - p) * motion.slidePx}px)`,
});
