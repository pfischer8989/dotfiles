import {alpha, color, radius, size, space, stroke} from '../../shared/theme';
import {body, heading} from '../kit';

/** A small label: a kind, a role, a badge. Not something an episode can ask for by itself. */
export const Chip: React.FC<{children: React.ReactNode; tone?: string; plain?: boolean}> = ({children, tone = color.muted, plain}) => (
  <span
    style={{
      ...(plain ? body(size.small) : heading(size.small)),
      color: tone,
      padding: `0 ${space.sm}px`,
      border: `${stroke.thin}px solid ${alpha(tone, 0.6)}`,
      borderRadius: radius.sm,
      background: color.bg,
      whiteSpace: 'nowrap',
    }}
  >
    {children}
  </span>
);
