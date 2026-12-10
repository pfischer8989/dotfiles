import {color, motion, radius, size, space, stroke} from '../../shared/theme';
import {body, mix, Part, ramp, useScene} from '../kit';
import {arrowhead, at, connect, path} from './geometry';

/** Drawn over the scene, in the scene's own (un-zoomed) coordinates. */
export const Link: React.FC<Part<'Link'> & {shift: number}> = ({id, props, start, shift}) => {
  const {frame, fps, cue, rects, lit, shown, dim} = useScene();
  const [a, b] = [rects[props.from], rects[props.to]];
  if (!a || !b) return null;
  const tunnel = props.style === 'reverse-tunnel';
  const direction = props.direction ?? 'forward';
  const curve = connect(a, b, shift);
  const d = path(curve);
  const drawn = ramp(frame, start, motion.draw, fps);
  const dialFrom = props.dialAt ? cue(props.dialAt) : start + motion.draw * fps;
  const dial = ramp(frame, dialFrom, motion.focus, fps, (t) => t);
  const open = tunnel ? ramp(frame, dialFrom + motion.focus * fps, motion.highlightRamp, fps) : 0;
  const flowFrom = props.flowAt ? cue(props.flowAt) : tunnel ? dialFrom + motion.focus * 2 * fps : start + motion.draw * fps;
  const tone = tunnel ? color.accent : mix(lit(id), props.style === 'dashed' ? color.muted : color.text, color.accent);
  const packets = props.packets ?? tunnel;
  const every = (typeof packets === 'number' ? packets : motion.packetEvery) * fps;
  const travel = motion.packetTravel * fps;
  const dots: number[] = [];
  if (packets && frame >= flowFrom) {
    for (let k = Math.max(0, Math.ceil((frame - flowFrom - travel) / every)); flowFrom + k * every <= frame; k++) {
      dots.push((frame - flowFrom - k * every) / travel);
    }
  }
  const back = tunnel ? direction === 'forward' : direction === 'reverse';
  const spots = dots.flatMap((t) => (direction === 'both' ? [t, 1 - t] : [back ? 1 - t : t]));
  const label = at(curve, props.labelAt ?? 0.5);
  const faded = shown(id) * dim(id);
  return (
    <>
      <svg width="100%" height="100%" style={{position: 'absolute', inset: 0, opacity: faded}}>
        <mask id={`draw-${id}`} maskUnits="userSpaceOnUse" x={0} y={0} width="100%" height="100%">
          <path d={d} fill="none" stroke="white" strokeWidth={40} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - drawn} />
        </mask>
        <g mask={`url(#draw-${id})`} fill="none" stroke={tone} strokeWidth={stroke.link}>
          {props.style === 'dashed' || tunnel ? <path d={d} strokeDasharray="14 10" /> : <path d={d} />}
          {tunnel ? <path d={d} opacity={open} /> : null}
        </g>
        {direction !== 'reverse' ? <polygon points={arrowhead(curve, 'end')} fill={tone} opacity={ramp(frame, start + motion.draw * 0.8 * fps, 0.2, fps)} /> : null}
        {direction !== 'forward' ? <polygon points={arrowhead(curve, 'start')} fill={tone} opacity={drawn} /> : null}
        {tunnel && dial > 0 && dial < 1 ? <circle cx={at(curve, dial).x} cy={at(curve, dial).y} r={13} fill={color.accent} /> : null}
        {spots.map((t, i) => <circle key={i} cx={at(curve, t).x} cy={at(curve, t).y} r={8} fill={color.accent} />)}
      </svg>
      {props.label ? (
        <div
          data-label={id}
          style={{
            ...body(size.small), position: 'absolute', left: label.x, top: label.y, transform: 'translate(-50%, -50%)', width: 'max-content', maxWidth: 240,
            textAlign: 'center', padding: `${space.xs / 2}px ${space.sm}px`, background: color.bg, borderRadius: radius.sm, opacity: faded * drawn,
          }}
        >
          {props.label}
        </div>
      ) : null}
    </>
  );
};
