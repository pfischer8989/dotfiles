import {color, motion, size, space} from '../../shared/theme';
import {body, fadeUp, heading, Part, ramp, useScene} from '../kit';

export const Outro: React.FC<Part<'Outro'>> = ({props, start}) => {
  const {frame, fps, cue} = useScene();
  const last = Math.max(start, ...props.lines.map((l) => cue(l.at)));
  const after = ramp(frame, last + motion.enter * fps, motion.enter, fps);
  return (
    <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center', gap: space.lg}}>
      <div style={{flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: space.lg}}>
        {props.lines.map((l, i) => (
          <div key={i} style={{...heading(size.outro), textTransform: 'none', ...fadeUp(ramp(frame, cue(l.at), motion.enter, fps))}}>{l.text}</div>
        ))}
      </div>
      <div style={{...body(size.small, 400), color: color.muted, opacity: after}}>
        {(props.sources ?? []).map((s, i) => <div key={i}>{s.publisher}, {s.title}</div>)}
      </div>
      {props.footnote ? <div style={{...body(size.small, 400), color: color.muted, opacity: after}}>{props.footnote}</div> : null}
      {props.wordmark !== false ? <div style={{...heading(size.small), textTransform: 'none', color: color.muted}}>catdevtech</div> : null}
    </div>
  );
};
