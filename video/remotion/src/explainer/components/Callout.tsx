import {alpha, color, radius, size, space, stroke} from '../../shared/theme';
import {body, Part, useScene} from '../kit';

const TONE = {point: color.accent, warning: color.warn, note: color.muted};

export const Callout: React.FC<Part<'Callout'>> = ({id, props}) => {
  const t = useScene().lit(id);
  return (
    <div
      style={{
        ...body(size.callout), padding: `${space.md}px ${space.lg}px`, maxWidth: 1000, background: color.panel, borderRadius: radius.md,
        borderLeft: `${stroke.bar}px solid ${TONE[props.kind]}`, boxShadow: `0 0 0 ${t * 5}px ${alpha(color.accent, 0.35 * t)}`,
      }}
    >
      {props.text}
    </div>
  );
};
