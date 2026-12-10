import {alpha, color, motion, radius, size, space, stroke} from '../../shared/theme';
import {mono, body, Part, ramp, useScene} from '../kit';

export const CodeBlock: React.FC<Part<'CodeBlock'>> = ({props, start}) => {
  const {frame, fps, cue} = useScene();
  const lines = props.code.replace(/\n$/, '').split('\n');
  const reveal = props.reveal ?? 'lines';
  const begin = start + motion.enter * 0.5 * fps;
  let typed = Math.floor(Math.max(0, frame - begin) / (motion.codeChar * fps));
  return (
    <div style={{display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: space.sm, padding: space.lg, background: color.panel, borderRadius: radius.lg, border: `${stroke.thin}px solid ${color.line}`}}>
      {props.title || props.language ? (
        <div style={{...body(size.small), color: color.muted, display: 'flex', justifyContent: 'space-between', gap: space.lg}}>
          <span>{props.title}</span>
          <span>{props.language}</span>
        </div>
      ) : null}
      <div style={mono()}>
        {lines.map((text, i) => {
          const on = reveal === 'lines' ? ramp(frame, begin + i * motion.codeLine * fps, motion.codeLine, fps) : 1;
          const lit = Math.max(
            0,
            ...(props.highlight ?? [])
              .filter((h) => h.lines.includes(i + 1))
              .map((h) => Math.min(ramp(frame, cue(h.at), motion.highlightRamp, fps), h.until ? 1 - ramp(frame, cue(h.until), motion.highlightRamp, fps) : 1)),
          );
          const visible = reveal === 'type' ? text.slice(0, Math.max(0, typed)) : text;
          typed -= text.length;
          return (
            <div key={i} style={{opacity: on, whiteSpace: 'pre', padding: `0 ${space.sm}px`, background: alpha(color.accent, 0.15 * lit), boxShadow: `inset ${stroke.bar * lit}px 0 0 ${color.accent}`}}>
              {visible}
              <span style={{visibility: 'hidden'}}>{text.slice(visible.length) || ' '}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
