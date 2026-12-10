import {color, motion, size, space, stroke} from '../../shared/theme';
import {body, mix, Part, ramp, useScene} from '../kit';

const D = 64;

export const Steps: React.FC<Part<'Steps'>> = ({props}) => {
  const {frame, fps, cue} = useScene();
  const across = props.orientation !== 'vertical';
  // How far each step has arrived, 0 to 1; a step is past once the next one has.
  const here = props.items.map((it) => ramp(frame, cue(it.at), motion.highlightRamp, fps));
  return (
    <div style={{display: 'flex', flexDirection: across ? 'row' : 'column', alignItems: 'stretch', justifyContent: 'center'}}>
      {props.items.map((it, i) => {
        const on = here[i];
        const past = here[i + 1] ?? 0;
        const last = i === props.items.length - 1;
        return (
          <div
            key={i}
            style={{
              position: 'relative', flex: across ? '1 1 0' : '0 1 130px', minWidth: 0, display: 'flex',
              flexDirection: across ? 'column' : 'row', alignItems: 'center', gap: space.md, padding: across ? `0 ${space.xs}px` : 0,
            }}
          >
            {last ? null : (
              <div
                style={{
                  position: 'absolute', background: color.line,
                  ...(across
                    ? {left: `calc(50% + ${D / 2}px)`, width: `calc(100% - ${D}px)`, top: D / 2 - stroke.thin / 2, height: stroke.link}
                    : {top: `calc(50% + ${D / 2}px)`, height: `calc(100% - ${D}px)`, left: D / 2 - stroke.thin / 2, width: stroke.link}),
                }}
              >
                <div style={{background: color.accent, ...(across ? {width: `${past * 100}%`, height: '100%'} : {height: `${past * 100}%`, width: '100%'})}} />
              </div>
            )}
            <div
              style={{
                ...body(size.label), width: D, height: D, borderRadius: D / 2, flexShrink: 0, display: 'flex', alignItems: 'center', justifyContent: 'center',
                transform: `scale(${1 + 0.15 * on * (1 - past)})`,
                border: `${stroke.link}px solid ${mix(on, color.line, past > 0.5 ? color.muted : color.accent)}`,
                background: mix(on, color.bg, mix(past, color.accent, color.panel)), color: mix(on, color.muted, mix(past, color.bg, color.text)),
              }}
            >
              {past > 0.5 ? '✓' : i + 1}
            </div>
            <span style={{...body(size.label), textAlign: across ? 'center' : 'left', opacity: 0.35 + 0.65 * on, color: mix(past, color.text, color.muted)}}>{it.text}</span>
          </div>
        );
      })}
    </div>
  );
};
