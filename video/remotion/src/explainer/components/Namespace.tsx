import {color, motion, radius, size, space} from '../../shared/theme';
import {heading, Part, ramp, useScene} from '../kit';
import {Flow, Frame} from './Frame';

export const Namespace: React.FC<Part<'Namespace'>> = ({id, props, start, children}) => {
  const {frame, fps} = useScene();
  return (
    <div style={{position: 'relative', display: 'flex', flexDirection: 'column', padding: `${space.xl}px ${space.lg}px ${space.lg}px`}}>
      <Frame id={id} start={start} tone={color.muted} corner={radius.sm} dashed />
      <span
        style={{
          ...heading(size.small), color: color.muted, position: 'absolute', top: 0, left: space.lg, transform: 'translateY(-50%)',
          padding: `0 ${space.xs}px`, background: color.bg, borderRadius: radius.sm, textTransform: 'none', whiteSpace: 'nowrap',
          opacity: ramp(frame, start + motion.draw * 0.5 * fps, motion.enter, fps),
        }}
      >
        {props.name}
      </span>
      <Flow flow={props.flow}>{children}</Flow>
    </div>
  );
};
