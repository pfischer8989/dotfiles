import {alpha, color, motion, radius, size, space, stroke} from '../../shared/theme';
import {body, mix, Part, ramp, useScene} from '../kit';
import {Chip} from './Chip';

const LOOK = {
  running: {border: color.text, dot: color.ok},
  pending: {border: color.line, dot: color.line},
  failed: {border: color.bad, dot: color.bad},
};

export const Pod: React.FC<Part<'Pod'>> = ({id, props}) => {
  const {frame, fps, cue, lit} = useScene();
  // The state now, and how far into it we are: a change fades over the highlight ramp.
  let from = props.state ?? 'running';
  let to = from;
  let t = 1;
  for (const change of props.stateAt ?? []) {
    if (frame >= cue(change.at)) {
      from = to;
      to = change.state;
      t = ramp(frame, cue(change.at), motion.highlightRamp, fps);
    }
  }
  const border = mix(lit(id), mix(t, LOOK[from].border, LOOK[to].border), color.accent);
  const stacked = (props.replicas ?? 1) > 1;
  const badges = props.badges ?? [];
  const glow = lit(id);
  const shadows = [
    `0 0 0 ${glow * 5}px ${alpha(color.accent, 0.35 * glow)}`,
    ...(stacked
      ? [`7px 7px 0 -1px ${color.bg}`, `7px 7px 0 1px ${color.line}`, `14px 14px 0 -1px ${color.bg}`, `14px 14px 0 1px ${color.line}`]
      : []),
  ];
  return (
    <div style={{position: 'relative', display: 'flex', flexDirection: 'column', alignItems: 'flex-end', paddingRight: stacked ? 14 : 0, paddingBottom: stacked ? 14 : 0}}>
      {badges.length ? (
        // The chips overlap the pill's top edge, and count as part of the pod's box.
        <div style={{display: 'flex', gap: space.xs, marginBottom: -space.sm, marginRight: space.sm, position: 'relative', zIndex: 1}}>
          {badges.map((b) => <Chip key={b} plain tone={color.accent}>{b}</Chip>)}
        </div>
      ) : null}
      <div
        style={{
          display: 'flex', alignItems: 'center', gap: space.sm, padding: `${space.sm}px ${space.md}px`, minWidth: '100%', background: color.bg,
          border: `${stroke.thin}px ${to === 'pending' ? 'dashed' : 'solid'} ${border}`, borderRadius: radius.md, boxShadow: shadows.join(', '),
        }}
      >
        <span style={{width: 14, height: 14, borderRadius: 7, flexShrink: 0, background: mix(t, LOOK[from].dot, LOOK[to].dot)}} />
        <span style={{...body(), whiteSpace: 'nowrap', flex: 1}}>{props.name}</span>
        {stacked ? <span style={{...body(size.small), color: color.muted}}>×{props.replicas}</span> : null}
      </div>
    </div>
  );
};
