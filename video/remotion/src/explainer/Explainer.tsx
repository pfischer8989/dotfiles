import {AbsoluteFill, Audio, CalculateMetadataFunction, Sequence, staticFile} from 'remotion';
import {useFonts} from '../shared/fonts';
import {color} from '../shared/theme';
import {Scene} from './components/Scene';
import {Episode, episodeFrames, sceneFrames, Voice} from './episode';

// `voiceData` is read from voice.json when the composition loads; `auditing` makes every
// frame print what doesn't fit (the stills command turns it on).
export type ExplainerProps = Episode & {voiceData?: Voice; auditing?: boolean};

export const explainerMetadata: CalculateMetadataFunction<ExplainerProps> = async ({props}) => {
  const voiceData: Voice = props.voice ? await fetch(staticFile(props.voice)).then((r) => r.json()) : {total_s: 0, beats: []};
  return {
    fps: props.fps,
    width: props.width,
    height: props.height,
    durationInFrames: episodeFrames(props, voiceData),
    props: {...props, voiceData},
  };
};

export const Explainer: React.FC<ExplainerProps> = (e) => {
  const ready = useFonts();
  const total = episodeFrames(e, e.voiceData);
  const beats = e.voiceData?.beats ?? [];
  return (
    <AbsoluteFill style={{backgroundColor: color.bg}}>
      <style>{'.explainer, .explainer * { box-sizing: border-box; }'}</style>
      {ready
        ? e.scenes.map((s, i) => {
            const {from, length} = sceneFrames(e, i, total);
            return (
              <Sequence key={s.id} name={`${s.id} ${s.title}`} from={from} durationInFrames={length} layout="none">
                <Scene scene={s} episode={e} beats={beats} from={from} first={i === 0} auditing={e.auditing} />
              </Sequence>
            );
          })
        : null}
      {e.audio ? (
        <Sequence from={Math.round(e.leadIn * e.fps)} layout="none">
          <Audio src={staticFile(e.audio)} />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};
