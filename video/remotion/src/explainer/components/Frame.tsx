import {color, motion, stroke} from '../../shared/theme';
import {mix, ramp, useScene} from '../kit';

/** A border that draws itself on, for Cluster and Namespace. */
export const Frame: React.FC<{id: string; start: number; tone: string; corner: number; dashed?: boolean; fill?: string}> = ({
  id, start, tone, corner, dashed, fill,
}) => {
  const {frame, fps, lit} = useScene();
  const drawn = ramp(frame, start, motion.draw, fps);
  const t = lit(id);
  const box = {x: stroke.link, y: stroke.link, rx: corner, style: {width: `calc(100% - ${stroke.link * 2}px)`, height: `calc(100% - ${stroke.link * 2}px)`}};
  const line = {fill: 'none', stroke: mix(t, tone, color.accent), strokeWidth: stroke.thin + t * 2};
  return (
    <svg width="100%" height="100%" style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
      {fill ? <rect {...box} fill={fill} opacity={drawn} /> : null}
      {dashed ? (
        <>
          <mask id={`draw-${id}`} maskUnits="userSpaceOnUse" x="-1%" y="-1%" width="102%" height="102%">
            <rect {...box} fill="none" stroke="white" strokeWidth={stroke.bar * 2} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - drawn} />
          </mask>
          <rect {...box} {...line} strokeDasharray="12 9" mask={`url(#draw-${id})`} />
        </>
      ) : (
        <rect {...box} {...line} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - drawn} />
      )}
    </svg>
  );
};

/** Where a container's children go. */
export const Flow: React.FC<{flow?: 'row' | 'column'; children?: React.ReactNode}> = ({flow = 'row', children}) => (
  <div
    style={{
      flex: 1, minHeight: 0, display: 'flex', flexDirection: flow, flexWrap: flow === 'row' ? 'wrap' : 'nowrap',
      alignContent: 'stretch', alignItems: 'stretch', justifyContent: 'center', gap: 24,
    }}
  >
    {children}
  </div>
);
