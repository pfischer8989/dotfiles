import {alpha, color, motion, radius, size, space, stroke} from '../../shared/theme';
import {body, heading, mix, mono, Part, ramp, useScene} from '../kit';
import {Chip} from './Chip';

export const ResourceCard: React.FC<Part<'ResourceCard'>> = ({id, props, start}) => {
  const {frame, fps, cue, lit} = useScene();
  const t = lit(id);
  const platform = props.variant === 'platform';
  return (
    <div
      style={{
        display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: space.sm, padding: space.lg, background: color.panel, minWidth: 260,
        borderRadius: radius.lg, border: `${stroke.thin}px solid ${mix(t, color.line, color.accent)}`,
        boxShadow: `0 0 0 ${t * 5}px ${alpha(color.accent, 0.35 * t)}`, ...(platform ? {minHeight: 220} : {}),
      }}
    >
      {platform ? <span style={body(size.callout)}>{props.kind}</span> : <Chip tone={color.accent}>{props.kind}</Chip>}
      {props.name ? (
        <span style={platform ? {...body(size.small, 400), color: color.muted} : body(size.callout)}>{props.name}</span>
      ) : null}
      {(props.fields ?? []).map((f) => {
        const wash = f.highlight ? ramp(frame, f.at ? cue(f.at) : start, motion.highlightRamp, fps) : 0;
        return (
          <div key={f.k} style={{...mono(size.small), width: '100%', padding: `0 ${space.xs}px`, background: alpha(color.accent, 0.15 * wash), boxShadow: `inset ${4 * wash}px 0 0 ${color.accent}`}}>
            <span style={{color: color.muted}}>{f.k}:</span> {f.v}
          </div>
        );
      })}
      {props.badge ? <div style={{marginTop: 'auto'}}><Chip plain tone={color.accent}>{props.badge}</Chip></div> : null}
    </div>
  );
};
