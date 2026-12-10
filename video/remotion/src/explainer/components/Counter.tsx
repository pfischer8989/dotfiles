import {interpolate} from 'remotion';
import {color, motion, size, space} from '../../shared/theme';
import {body, easeInOut, heading, mix, Part, pulse, useScene} from '../kit';

export const Counter: React.FC<Part<'Counter'>> = ({props}) => {
  const {frame, fps, cue} = useScene();
  const [a, b] = [cue(props.startAt), cue(props.endAt)];
  const n = interpolate(frame, [a, Math.max(a + 1, b)], [props.from, props.to], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: easeInOut});
  const show = (x: number) => (props.format === '1dp' ? x.toFixed(1) : String(Math.round(x)));
  const landed = pulse(frame, b, b + motion.highlightRamp * fps, motion.highlightRamp, fps);
  // The widest value holds the space, so nothing shifts while it counts.
  const widest = [show(props.from), show(props.to)].sort((x, y) => y.length - x.length)[0];
  return (
    <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', gap: space.xs}}>
      {props.label ? <div style={{...body(size.label), color: color.muted}}>{props.label}</div> : null}
      <div style={{display: 'flex', alignItems: 'baseline', gap: space.md}}>
        <div style={{...heading(size.counter), lineHeight: 1.3, position: 'relative', color: mix(landed, color.white, color.accent)}}>
          <span style={{visibility: 'hidden'}}>{widest}</span>
          <span style={{position: 'absolute', right: 0, top: 0}}>{show(n)}</span>
        </div>
        {props.unit ? <div style={{...body(size.outro), color: color.muted}}>{props.unit}</div> : null}
      </div>
    </div>
  );
};
