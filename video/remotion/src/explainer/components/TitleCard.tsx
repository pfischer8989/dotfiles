import {color, motion, size, space, stroke} from '../../shared/theme';
import {body, fadeUp, heading, Part, ramp, useScene} from '../kit';

export const TitleCard: React.FC<Part<'TitleCard'>> = ({props, start}) => {
  const {frame, fps} = useScene();
  const rule = ramp(frame, start + motion.enter * fps, motion.draw, fps);
  return (
    <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: space.lg}}>
      {props.eyebrow ? <div style={{...heading(size.small), color: color.muted}}>{props.eyebrow}</div> : null}
      <div style={heading(size.title)}>{props.title}</div>
      <div style={{width: 120 * rule, height: stroke.bar, background: color.accent}} />
      {props.subtitle ? (
        <div style={{...body(size.subtitle, 400), color: color.muted, ...fadeUp(rule)}}>{props.subtitle}</div>
      ) : null}
    </div>
  );
};
