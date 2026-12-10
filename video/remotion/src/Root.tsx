import {Composition} from 'remotion';
import {Explainer, explainerMetadata, ExplainerProps} from './explainer/Explainer';
import {MusicVideo, Timeline, timelineFrames} from './MusicVideo';

const example: Timeline = {
  fps: 24,
  width: 1920,
  height: 1080,
  shots: [],
  titles: [],
  audio: null,
};

const episode: ExplainerProps = {
  version: 1,
  topic: '',
  title: '',
  channel: 'catdevtech',
  fps: 30,
  width: 1920,
  height: 1080,
  voice: '',
  audio: '',
  leadIn: 0.6,
  tail: 4,
  scenes: [],
};

export const RemotionRoot: React.FC = () => (
  <>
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
  <Composition
    id="Explainer"
    component={Explainer}
    defaultProps={episode}
    // Length comes from the episode's voice.json.
    calculateMetadata={explainerMetadata}
    fps={30}
    width={1920}
    height={1080}
    durationInFrames={1}
  />
  </>
);
