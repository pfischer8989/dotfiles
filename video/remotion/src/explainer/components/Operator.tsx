import {alpha, color, motion, size, space, stroke} from '../../shared/theme';
import {heading, mix, Part, useScene} from '../kit';

const R = 50;

export const Operator: React.FC<Part<'Operator'>> = ({id, props, start}) => {
  const {frame, fps, cue, lit} = useScene();
  const from = props.loopAt ? cue(props.loopAt) : start;
  const turning = props.loop !== false && frame > from;
  const angle = turning ? (((frame - from) / fps / motion.loop) * 360) % 360 : 0;
  const t = lit(id);
  return (
    <div style={{display: 'flex', flexDirection: 'column', alignItems: 'center', gap: space.sm}}>
      <svg width={R * 2 + 24} height={R * 2 + 24} viewBox={`${-R - 12} ${-R - 12} ${R * 2 + 24} ${R * 2 + 24}`}>
        <circle r={R} fill={color.panel} stroke={alpha(color.accent, 0.35)} strokeWidth={stroke.bar} />
        <g transform={`rotate(${angle})`} stroke={mix(t, color.accent, color.white)} fill="none" strokeWidth={stroke.bar} strokeLinecap="round">
          <path d={`M 0 ${-R} A ${R} ${R} 0 1 1 ${-R} 0`} />
          <path d={`M ${-R - 12} 12 L ${-R} -4 L ${-R + 12} 12`} />
        </g>
        <circle r={12} fill={color.accent} />
      </svg>
      <span style={{...heading(size.small), textAlign: 'center', textTransform: 'none', width: 250}}>{props.name}</span>
    </div>
  );
};
