import {alpha, color, motion, radius, size, space} from '../../shared/theme';
import {heading, Part, ramp, useScene} from '../kit';
import {Chip} from './Chip';
import {Flow, Frame} from './Frame';

const TONE = {management: color.accent, hosted: color.text, standalone: color.muted, cloud: color.line};

export const Cluster: React.FC<Part<'Cluster'>> = ({id, props, start, children}) => {
  const {frame, fps} = useScene();
  const named = ramp(frame, start + motion.draw * 0.5 * fps, motion.enter, fps);
  return (
    <div style={{position: 'relative', display: 'flex', flexDirection: 'column', gap: space.xl, padding: space.lg}}>
      <Frame id={id} start={start} tone={TONE[props.kind]} corner={radius.xl} dashed={props.kind === 'cloud'} fill={alpha(color.panel, 0.4)} />
      <div style={{position: 'relative', display: 'flex', flexWrap: 'wrap', gap: space.md, alignItems: 'center', opacity: named}}>
        <span style={heading(size.label)}>{props.label}</span>
        {props.chip ? <Chip>{props.chip}</Chip> : null}
      </div>
      <Flow flow={props.flow}>{children}</Flow>
    </div>
  );
};
