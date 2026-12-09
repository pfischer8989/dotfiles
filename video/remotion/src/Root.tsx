import {Composition} from 'remotion';
import {MusicVideo, Timeline, timelineFrames} from './MusicVideo';

const example: Timeline = {
  fps: 24,
  width: 1920,
  height: 1080,
  shots: [],
  titles: [],
  audio: null,
};

export const RemotionRoot: React.FC = () => (
  <Composition
    id="MusicVideo"
    component={MusicVideo}
    defaultProps={example}
    // Size, fps and length come from the timeline passed with --props.
    calculateMetadata={({props}) => ({
      fps: props.fps,
      width: props.width,
      height: props.height,
      durationInFrames: Math.max(1, timelineFrames(props)),
    })}
    fps={24}
    width={1920}
    height={1080}
    durationInFrames={1}
  />
);
