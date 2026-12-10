import {alpha, color, motion, radius, size, space, stroke} from '../../shared/theme';
import {body, fadeUp, heading, Part, ramp, useScene} from '../kit';
import type {CompareSide} from '../props';

const Side: React.FC<{side: CompareSide; strong: boolean}> = ({side, strong}) => {
  const {frame, fps, cue} = useScene();
  return (
    <div
      style={{
        flex: '1 1 0', minWidth: 0, display: 'flex', flexDirection: 'column', gap: space.lg, padding: space.xl, borderRadius: radius.xl,
        background: alpha(color.panel, 0.6), border: `${stroke.thin}px solid ${strong ? color.accent : color.line}`,
      }}
    >
      <div style={{...heading(), color: strong ? color.accent : color.text}}>{side.heading}</div>
      {side.items.map((it, i) => (
        <div key={i} style={{display: 'flex', gap: space.md, alignItems: 'baseline', ...fadeUp(ramp(frame, cue(it.at), motion.enter, fps))}}>
          <span style={{width: 12, height: 12, flexShrink: 0, background: strong ? color.accent : color.muted}} />
          <span style={body()}>{it.text}</span>
        </div>
      ))}
    </div>
  );
};

export const Compare: React.FC<Part<'Compare'>> = ({props}) => (
  <div style={{display: 'flex', alignItems: 'stretch', gap: space.lg}}>
    <Side side={props.left} strong={props.emphasis === 'left'} />
    <div style={{alignSelf: 'center', ...heading(), color: color.muted, textTransform: 'none'}}>{props.divider === 'arrow' ? '→' : 'vs'}</div>
    <Side side={props.right} strong={props.emphasis === 'right'} />
  </div>
);
