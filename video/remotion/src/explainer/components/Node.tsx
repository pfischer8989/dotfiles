import {alpha, color, motion, radius, size, space, stroke} from '../../shared/theme';
import {body, mix, Part, ramp, useScene} from '../kit';
import {Chip} from './Chip';
import {Flow} from './Frame';

export const Node: React.FC<Part<'Node'>> = ({id, props, start, children}) => {
  const {frame, fps, lit} = useScene();
  const t = lit(id);
  const cap = props.capacity;
  const filled = ramp(frame, start, motion.fill, fps);
  return (
    <div
      style={{
        position: 'relative', display: 'flex', flexDirection: 'column', gap: space.md, padding: space.md, minWidth: 190,
        background: color.panel, borderRadius: radius.lg, border: `${stroke.thin}px solid ${mix(t, color.line, color.accent)}`,
        boxShadow: `0 0 0 ${t * 5}px ${alpha(color.accent, 0.35 * t)}`,
      }}
    >
      <div style={{display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: space.sm}}>
        <span style={{...body(), whiteSpace: 'nowrap'}}>{props.label}</span>
        {props.role ? <Chip>{props.role}</Chip> : null}
        {(props.badges ?? []).map((b) => <Chip key={b} plain tone={color.accent}>{b}</Chip>)}
      </div>
      <Flow flow={props.flow}>{children}</Flow>
      {cap ? (
        <div>
          {cap.label ? <div style={{...body(size.small), color: color.muted}}>{cap.label}</div> : null}
          <div style={{height: space.xs, borderRadius: space.xs, background: color.line, overflow: 'hidden'}}>
            <div style={{height: '100%', width: `${Math.min(1, cap.used) * filled * 100}%`, background: cap.used > 0.8 ? color.warn : color.muted}} />
          </div>
        </div>
      ) : null}
    </div>
  );
};
