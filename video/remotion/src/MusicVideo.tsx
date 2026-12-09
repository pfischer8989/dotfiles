import {
  AbsoluteFill,
  Audio,
  interpolate,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
} from 'remotion';

// All times are seconds on the cut's own timeline unless named otherwise.
// Files are relative to the video folder (render with --public-dir=<video folder>).
export type Shot = {
  shot?: number;            // the shot number in the plan
  file: string;             // e.g. "clips/shot-03.mp4"
  start: number;            // where it starts in the cut
  duration: number;         // how long it's on screen
  trimStart?: number;       // seconds skipped at the head of the clip
  transition?: 'cut' | 'dissolve';  // into this shot
  transitionSeconds?: number;        // dissolve length (default 0.5)
  fit?: 'cover' | 'contain';
};

export type Title = {
  text: string;
  start: number;
  duration: number;
  position?: 'center' | 'bottom';
};

export type Timeline = {
  fps: number;
  width: number;
  height: number;
  shots: Shot[];
  titles?: Title[];
  // Optional music bed for a preview; the mix stage puts the master on with ffmpeg.
  audio?: {file: string; songStart: number; fadeIn?: number; fadeOut?: number} | null;
};

export const timelineFrames = (t: Timeline): number => {
  const end = Math.max(0, ...t.shots.map((s) => s.start + s.duration), ...(t.titles ?? []).map((x) => x.start + x.duration));
  return Math.round(end * t.fps);
};

const ShotView: React.FC<{s: Shot; fps: number}> = ({s, fps}) => {
  const frame = useCurrentFrame();
  const fade = s.transition === 'dissolve' ? Math.max(1, Math.round((s.transitionSeconds ?? 0.5) * fps)) : 0;
  const opacity = fade ? interpolate(frame, [0, fade], [0, 1], {extrapolateRight: 'clamp'}) : 1;
  return (
    <AbsoluteFill style={{opacity}}>
      <OffthreadVideo
        src={staticFile(s.file)}
        muted
        trimBefore={Math.round((s.trimStart ?? 0) * fps)}
        style={{width: '100%', height: '100%', objectFit: s.fit ?? 'cover'}}
      />
    </AbsoluteFill>
  );
};

const TitleView: React.FC<{t: Title; fps: number}> = ({t, fps}) => {
  const frame = useCurrentFrame();
  const len = Math.round(t.duration * fps);
  const edge = Math.min(Math.round(0.5 * fps), Math.floor(len / 3));
  const opacity = interpolate(frame, [0, edge, len - edge, len], [0, 1, 1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <AbsoluteFill
      style={{
        justifyContent: t.position === 'bottom' ? 'flex-end' : 'center',
        alignItems: 'center',
        paddingBottom: t.position === 'bottom' ? '8%' : 0,
        opacity,
      }}
    >
      <div style={{color: 'white', fontFamily: 'Helvetica Neue, Arial, sans-serif', fontSize: 64, letterSpacing: 6, textShadow: '0 2px 12px rgba(0,0,0,0.6)'}}>
        {t.text}
      </div>
    </AbsoluteFill>
  );
};

export const MusicVideo: React.FC<Timeline> = (t) => {
  const total = timelineFrames(t);
  const audio = t.audio;
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      {t.shots.map((s, i) => (
        <Sequence key={i} from={Math.round(s.start * t.fps)} durationInFrames={Math.max(1, Math.round(s.duration * t.fps))}>
          <ShotView s={s} fps={t.fps} />
        </Sequence>
      ))}
      {(t.titles ?? []).map((x, i) => (
        <Sequence key={`t${i}`} from={Math.round(x.start * t.fps)} durationInFrames={Math.max(1, Math.round(x.duration * t.fps))}>
          <TitleView t={x} fps={t.fps} />
        </Sequence>
      ))}
      {audio ? (
        <Audio
          src={staticFile(audio.file)}
          trimBefore={Math.round(audio.songStart * t.fps)}
          volume={(f) => {
            const fi = Math.max(1, Math.round((audio.fadeIn ?? 0.5) * t.fps));
            const fo = Math.max(1, Math.round((audio.fadeOut ?? 1) * t.fps));
            return Math.min(
              interpolate(f, [0, fi], [0, 1], {extrapolateRight: 'clamp'}),
              interpolate(f, [total - fo, total], [1, 0], {extrapolateLeft: 'clamp'}),
            );
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};
