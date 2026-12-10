import {useLayoutEffect, useMemo, useRef, useState} from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {color, frameSize, motion, space, stroke} from '../../shared/theme';
import {Beat, ElementSpec, Episode, resolveCue, SceneSpec} from '../episode';
import {easeInOut, pulse, ramp, Rect, SceneClock, SceneContext} from '../kit';
import {Callout} from './Callout';
import {Cluster} from './Cluster';
import {CodeBlock} from './CodeBlock';
import {Compare} from './Compare';
import {Counter} from './Counter';
import {connect, path} from './geometry';
import {Link} from './Link';
import {Namespace} from './Namespace';
import {Node} from './Node';
import {Operator} from './Operator';
import {Outro} from './Outro';
import {Pod} from './Pod';
import {ResourceCard} from './ResourceCard';
import {SourceTag} from './SourceTag';
import {Steps} from './Steps';
import {TitleCard} from './TitleCard';

const PARTS = {TitleCard, Cluster, Node, Namespace, Pod, ResourceCard, Operator, Compare, Counter, Steps, CodeBlock, Callout, Outro};
const FILLS = new Set(['TitleCard', 'Cluster', 'Node', 'Namespace', 'Compare', 'Steps', 'CodeBlock', 'Outro']);
const BOXES = new Set(['Cluster', 'Node', 'Namespace']);
// Drawn over the scene rather than laid out in it.
const floats = (e: ElementSpec) => e.type === 'Link' || e.type === 'Focus' || (e.type === 'Callout' && !e.place && Boolean(e.props.anchor));

const childrenOf = (e: ElementSpec): ElementSpec[] => ('children' in e && e.children) || [];

/** Every element, with its chain of parents and its stagger among siblings that enter together. */
const index = (list: ElementSpec[], parents: string[] = []): {spec: ElementSpec; parents: string[]; turn: number}[] =>
  list.flatMap((spec, i) => [
    {spec, parents, turn: list.slice(0, i).filter((o) => o.enter === spec.enter && !floats(o)).length},
    ...index(childrenOf(spec), [...parents, spec.id]),
  ]);

const Placed: React.FC<{spec: ElementSpec; start: (id: string) => number; nested?: boolean; stretch?: boolean}> = ({spec, start, nested, stretch}) => (
  <SceneContext.Consumer>
    {(scene) => {
      if (!scene || floats(spec)) return null;
      const Comp = PARTS[spec.type as keyof typeof PARTS] as React.FC<{id: string; props: unknown; start: number; children?: React.ReactNode}>;
      const fills = FILLS.has(spec.type) || stretch;
      const p = scene.shown(spec.id);
      const slide = BOXES.has(spec.type) && spec.type !== 'Node' ? 0 : (1 - p) * motion.slidePx;
      const sideways = spec.type === 'Callout';
      const cell: React.CSSProperties = nested
        ? BOXES.has(spec.type) ? {flex: '1 1 auto'} : {alignSelf: 'center', flex: '0 0 auto'}
        : spec.place
          ? {
              gridColumn: `${spec.place.col} / span ${spec.place.w}`, gridRow: `${spec.place.row} / span ${spec.place.h}`,
              ...(fills ? {} : {placeSelf: 'center'}),
            }
          : stretch ? {flex: '1 1 0', minWidth: 260} : {gridColumn: '1 / -1', gridRow: '1 / -1', ...(fills ? {} : {placeSelf: 'center'})};
      return (
        <div
          data-eid={spec.id}
          data-leaf={BOXES.has(spec.type) ? undefined : ''}
          style={{
            position: 'relative', display: 'grid', minWidth: 0, minHeight: 0, maxWidth: '100%', ...cell,
            opacity: p * scene.dim(spec.id), transform: `translate${sideways ? 'X' : 'Y'}(${sideways ? -slide : slide}px)`,
          }}
        >
          <Comp id={spec.id} props={spec.props} start={start(spec.id)}>
            {childrenOf(spec).map((c) => <Placed key={c.id} spec={c} start={start} nested />)}
          </Comp>
        </div>
      );
    }}
  </SceneContext.Consumer>
);

const beside = (r: Rect, side: 'left' | 'right' | 'top' | 'bottom' = 'right'): React.CSSProperties =>
  ({
    right: {left: r.x + r.w + space.xl, top: r.y + r.h / 2, transform: 'translateY(-50%)'},
    left: {right: frameSize.width - r.x + space.xl, top: r.y + r.h / 2, transform: 'translateY(-50%)'},
    top: {left: r.x + r.w / 2, bottom: frameSize.height - r.y + space.xl, transform: 'translateX(-50%)'},
    bottom: {left: r.x + r.w / 2, top: r.y + r.h + space.xl, transform: 'translateX(-50%)'},
  })[side];

/** Prints what doesn't fit, for `explainer.py stills`. `view` is null while the scene is zoomed. */
const audit = (root: HTMLElement, scene: string, rects: Record<string, Rect>, seen: (id: string) => number, parents: Record<string, string[]>, zoomed: boolean) => {
  const say = (text: string) => console.log(`[explainer] LAYOUT ${scene} ${text}`);
  const ids = Object.keys(rects).filter((id) => seen(id) > 0.5);
  for (const id of ids) {
    const r = rects[id];
    if (!zoomed && (r.x < space.safe - 2 || r.y < space.safe - 2 || r.x + r.w > frameSize.width - space.safe + 2 || r.y + r.h > frameSize.height - space.safe + 2)) {
      say(`${id} runs outside the safe area`);
    }
    const parent = rects[parents[id]?.at(-1) ?? ''];
    if (parent && (r.x < parent.x - 2 || r.y < parent.y - 2 || r.x + r.w > parent.x + parent.w + 2 || r.y + r.h > parent.y + parent.h + 2)) {
      say(`${id} overflows ${parents[id].at(-1)}`);
    }
    const el = root.querySelector<HTMLElement>(`[data-eid="${id}"]`);
    if (el && el.hasAttribute('data-leaf') && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2)) say(`${id}'s content is bigger than its box`);
  }
  const overlap = (a: Rect, b: Rect) => Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) > 3 && Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y) > 3;
  ids.forEach((a, i) =>
    ids.slice(i + 1).forEach((b) => {
      if (!parents[a]?.includes(b) && !parents[b]?.includes(a) && overlap(rects[a], rects[b])) say(`${a} overlaps ${b}`);
    }),
  );
  root.querySelectorAll<HTMLElement>('[data-label]').forEach((el) => {
    if (Number(el.style.opacity) < 0.5) return;
    const r = {x: el.offsetLeft - el.offsetWidth / 2, y: el.offsetTop - el.offsetHeight / 2, w: el.offsetWidth, h: el.offsetHeight};
    for (const id of ids) {
      const leaf = root.querySelector(`[data-eid="${id}"]`)?.hasAttribute('data-leaf');
      if (leaf && overlap(r, rects[id])) say(`the label of ${el.dataset.label} covers ${id}`);
    }
  });
};

export const Scene: React.FC<{scene: SceneSpec; episode: Episode; beats: Beat[]; from: number; first: boolean; auditing?: boolean}> = ({scene, episode, beats, from, first, auditing}) => {
  const frame = useCurrentFrame();
  const {fps} = episode;
  const stage = useRef<HTMLDivElement>(null);
  const [rects, setRects] = useState<Record<string, Rect>>({});

  const all = useMemo(() => index(scene.elements), [scene]);
  const byId = useMemo(() => new Map(all.map((x) => [x.spec.id, x])), [all]);
  const cue = (c: string) => Math.round((episode.leadIn + resolveCue(c, beats, episode.scenes)) * fps) - from;
  const start = (id: string) => {
    const x = byId.get(id);
    return x ? cue(x.spec.enter) + x.turn * motion.stagger * fps : 0;
  };
  const shown = (id: string) => {
    const x = byId.get(id);
    if (!x) return 0;
    const out = x.spec.exit ? ramp(frame, cue(x.spec.exit), motion.enter, fps) : 0;
    return ramp(frame, start(id), motion.enter, fps) * (1 - out);
  };

  // Highlights: an element's own windows, and the pulses of any operator that reconciles it.
  const lit = (id: string) => {
    const own = (byId.get(id)?.spec.highlight ?? []).map((h) =>
      pulse(frame, cue(h.at), h.until ? cue(h.until) : cue(h.at) + motion.highlightHold * fps, motion.highlightRamp, fps));
    const pulses = all.flatMap(({spec}) => {
      if (spec.type !== 'Operator' || spec.props.loop === false) return [];
      const i = spec.props.reconciles.indexOf(id);
      const begin = spec.props.loopAt ? cue(spec.props.loopAt) : start(spec.id);
      if (i < 0 || frame < begin) return [];
      const turn = motion.loop * fps;
      const passed = (frame - begin - ((i + 0.5) / spec.props.reconciles.length) * turn) % turn;
      const t = passed / (motion.highlightRamp * fps);
      return t > 0 && t < 1 ? [Math.sin(t * Math.PI) * shown(spec.id)] : [];
    });
    return Math.max(0, ...own, ...pulses);
  };

  // Focus: the camera, and what it dims.
  const zooms = all.flatMap(({spec}) => {
    if (spec.type !== 'Focus') return [];
    const ids = [spec.props.target].flat();
    const boxes = ids.map((i) => rects[i]).filter(Boolean);
    const until = spec.props.until ?? spec.exit;
    const inAt = cue(spec.enter);
    const t = Math.min(ramp(frame, inAt, motion.focus, fps, easeInOut), until ? 1 - ramp(frame, cue(until) - motion.focus * fps, motion.focus, fps, easeInOut) : 1);
    if (t <= 0) return [];
    if (!boxes.length && Object.keys(rects).length) {
      console.log(`[explainer] LAYOUT ${scene.id} ${spec.id} has nothing to zoom on`);
    }
    if (!boxes.length) return [];
    const x0 = Math.min(...boxes.map((b) => b.x));
    const y0 = Math.min(...boxes.map((b) => b.y));
    const x1 = Math.max(...boxes.map((b) => b.x + b.w));
    const y1 = Math.max(...boxes.map((b) => b.y + b.h));
    const {width: W, height: H} = frameSize;
    const scale = Math.max(1, Math.min(spec.props.scale ?? 1.6, (W - space.safe * 2) / (x1 - x0), (H - space.safe * 2) / (y1 - y0)));
    const inside = (v: number, full: number) => Math.min(0, Math.max(full - full * scale, v));
    return [{ids, t, scale, dim: spec.props.dim ?? 0.25, x: inside(W / 2 - ((x0 + x1) / 2) * scale, W), y: inside(H / 2 - ((y0 + y1) / 2) * scale, H)}];
  });
  const zoom = zooms.sort((a, b) => b.t - a.t)[0];
  const related = (id: string) => {
    if (!zoom) return true;
    const x = byId.get(id);
    if (x?.spec.type === 'Link') return zoom.ids.includes(x.spec.props.from) || zoom.ids.includes(x.spec.props.to);
    return zoom.ids.some((t) => t === id || x?.parents.includes(t) || byId.get(t)?.parents.includes(id));
  };
  const dim = (id: string) => (zoom && !related(id) ? 1 - zoom.t * (1 - zoom.dim) : 1);

  // Boxes are measured with offsetLeft/Top, which ignore transforms: the zoom and the
  // entrance slides never move an anchor, and a still and a render agree.
  useLayoutEffect(() => {
    const root = stage.current;
    if (!root) return;
    const found: Record<string, Rect> = {};
    root.querySelectorAll<HTMLElement>('[data-eid]').forEach((el) => {
      const r = {x: 0, y: 0, w: el.offsetWidth, h: el.offsetHeight};
      for (let n: HTMLElement | null = el; n && n !== root; n = n.offsetParent as HTMLElement | null) {
        r.x += n.offsetLeft;
        r.y += n.offsetTop;
      }
      // An anchored callout is centred on its spot with a transform: count it here.
      const c = el.dataset.centre;
      if (c === 'y') r.y -= r.h / 2;
      if (c === 'x') r.x -= r.w / 2;
      found[el.dataset.eid as string] = r;
    });
    if (JSON.stringify(found) !== JSON.stringify(rects)) setRects(found);
    else if (auditing) {
      audit(root, scene.id, found, shown, Object.fromEntries(all.map((x) => [x.spec.id, x.parents])), Boolean(zoom));
    }
  });

  const clock: SceneClock = {frame, fps, cue, rects, shown, lit, dim};
  const top = scene.elements.filter((e) => !floats(e));
  const flows = scene.layout === 'row' || scene.layout === 'grid';
  const gridded = top.filter((e) => e.place || !flows);
  const flowed = top.filter((e) => !e.place && flows);
  const area: React.CSSProperties = {position: 'absolute', inset: space.safe, gap: space.gutter};
  const links = all.flatMap(({spec}) => (spec.type === 'Link' ? [spec] : []));
  const pair = (l: (typeof links)[number]) => [l.props.from, l.props.to].sort().join('|');
  const fade = first ? 1 : ramp(frame, 0, motion.crossfade, fps, (t) => t);
  const sources = scene.sources ?? [];
  const tagsFrom = (first ? episode.leadIn : motion.crossfade) * fps + motion.enter * fps;
  const tags = Math.min(ramp(frame, tagsFrom, motion.enter, fps), 1 - ramp(frame, tagsFrom + motion.sourceHold * fps, motion.enter, fps));

  return (
    <SceneContext.Provider value={clock}>
      <AbsoluteFill className="explainer" style={{backgroundColor: color.bg, opacity: fade, overflow: 'hidden'}}>
        <div
          ref={stage}
          style={{
            position: 'absolute', inset: 0, transformOrigin: '0 0',
            transform: zoom ? `translate(${zoom.x * zoom.t}px, ${zoom.y * zoom.t}px) scale(${1 + (zoom.scale - 1) * zoom.t})` : undefined,
          }}
        >
          <div style={{...area, display: 'grid', gridTemplateColumns: `repeat(${space.cols}, minmax(0, 1fr))`, gridTemplateRows: `repeat(${space.rows}, minmax(0, 1fr))`}}>
            {gridded.map((e) => <Placed key={e.id} spec={e} start={start} />)}
          </div>
          {flowed.length ? (
            <div
              style={{
                ...area,
                ...(scene.layout === 'row'
                  ? {display: 'flex', alignItems: 'center'}
                  : {display: 'grid', gridTemplateColumns: `repeat(${Math.min(3, flowed.length)}, minmax(0, 1fr))`, alignContent: 'center'}),
              }}
            >
              {flowed.map((e) => <Placed key={e.id} spec={e} start={start} stretch />)}
            </div>
          ) : null}
          {links.map((l) => {
            const same = links.filter((o) => pair(o) === pair(l));
            return <Link key={l.id} id={l.id} props={l.props} start={start(l.id)} shift={(same.indexOf(l) - (same.length - 1) / 2) * 64} />;
          })}
          <svg width="100%" height="100%" style={{position: 'absolute', inset: 0}} fill="none" stroke={color.muted} strokeWidth={stroke.thin}>
            {all.flatMap(({spec}) => {
              const own = rects[spec.id];
              if (!own) return [];
              const ends = spec.type === 'Operator' ? spec.props.reconciles : spec.type === 'Callout' && spec.props.anchor ? [spec.props.anchor] : [];
              return ends.flatMap((to) =>
                rects[to]
                  ? [<path key={`${spec.id}-${to}`} d={path(connect(own, rects[to]))} strokeDasharray={spec.type === 'Operator' ? '4 8' : undefined} opacity={0.7 * shown(spec.id) * shown(to) * dim(spec.id)} />]
                  : []);
            })}
          </svg>
          {all.map(({spec}) => {
            if (spec.type !== 'Callout' || !floats(spec)) return null;
            const r = rects[spec.props.anchor ?? ''];
            if (!r) return null;
            const p = shown(spec.id);
            const upright = spec.props.side === 'top' || spec.props.side === 'bottom';
            return (
              <div key={spec.id} data-eid={spec.id} data-leaf="" data-centre={upright ? 'x' : 'y'} style={{position: 'absolute', width: 'max-content', maxWidth: 420, ...beside(r, spec.props.side), opacity: p * dim(spec.id)}}>
                <Callout id={spec.id} props={spec.props} start={start(spec.id)} />
              </div>
            );
          })}
        </div>
        {sources.length ? (
          <div style={{position: 'absolute', left: space.safe, bottom: space.lg, opacity: tags, display: 'flex', gap: space.xl}}>
            {sources.map((s, i) => <SourceTag key={i} {...s} />)}
          </div>
        ) : null}
      </AbsoluteFill>
    </SceneContext.Provider>
  );
};
