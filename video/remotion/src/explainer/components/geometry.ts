import type {Rect} from '../kit';

export type Pt = {x: number; y: number};
export type Curve = [Pt, Pt, Pt, Pt]; // a cubic bezier

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

/** One end's spot on a shared edge: the middle of the overlap when the boxes face each other. */
const facing = (a0: number, a1: number, b0: number, b1: number): [number, number] => {
  const lo = Math.max(a0, b0);
  const hi = Math.min(a1, b1);
  if (hi - lo > 20) return [(lo + hi) / 2, (lo + hi) / 2];
  return [(a0 + a1) / 2, (b0 + b1) / 2];
};

/** The curve from one box's edge to another's. `shift` moves it sideways, for a second link between the same two. */
export const connect = (a: Rect, b: Rect, shift = 0): Curve => {
  const gapX = Math.max(b.x - (a.x + a.w), a.x - (b.x + b.w));
  const gapY = Math.max(b.y - (a.y + a.h), a.y - (b.y + b.h));
  if (gapX >= gapY) {
    const right = b.x + b.w / 2 >= a.x + a.w / 2;
    const [y0, y1] = facing(a.y, a.y + a.h, b.y, b.y + b.h);
    const p0 = {x: right ? a.x + a.w : a.x, y: clamp(y0 + shift, a.y, a.y + a.h)};
    const p1 = {x: right ? b.x : b.x + b.w, y: clamp(y1 + shift, b.y, b.y + b.h)};
    const bend = (p1.x - p0.x) / 2;
    return [p0, {x: p0.x + bend, y: p0.y}, {x: p1.x - bend, y: p1.y}, p1];
  }
  const down = b.y + b.h / 2 >= a.y + a.h / 2;
  const [x0, x1] = facing(a.x, a.x + a.w, b.x, b.x + b.w);
  const p0 = {x: clamp(x0 + shift, a.x, a.x + a.w), y: down ? a.y + a.h : a.y};
  const p1 = {x: clamp(x1 + shift, b.x, b.x + b.w), y: down ? b.y : b.y + b.h};
  const bend = (p1.y - p0.y) / 2;
  return [p0, {x: p0.x, y: p0.y + bend}, {x: p1.x, y: p1.y - bend}, p1];
};

export const at = ([a, b, c, d]: Curve, t: number): Pt => {
  const u = 1 - t;
  const f = (k: 'x' | 'y') => u * u * u * a[k] + 3 * u * u * t * b[k] + 3 * u * t * t * c[k] + t * t * t * d[k];
  return {x: f('x'), y: f('y')};
};

export const path = ([a, b, c, d]: Curve): string => `M ${a.x} ${a.y} C ${b.x} ${b.y} ${c.x} ${c.y} ${d.x} ${d.y}`;

/** An arrowhead's corners, at either end of a curve. */
export const arrowhead = (curve: Curve, end: 'start' | 'end', len = 22): string => {
  const tip = end === 'end' ? curve[3] : curve[0];
  const back = end === 'end' ? at(curve, 0.95) : at(curve, 0.05);
  const angle = Math.atan2(tip.y - back.y, tip.x - back.x);
  const corner = (d: number) => `${tip.x - len * Math.cos(angle + d)},${tip.y - len * Math.sin(angle + d)}`;
  return `${tip.x},${tip.y} ${corner(0.45)} ${corner(-0.45)}`;
};
