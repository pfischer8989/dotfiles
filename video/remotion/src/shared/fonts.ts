import {loadFont} from '@remotion/fonts';
import {useEffect, useState} from 'react';
import {cancelRender, continueRender, delayRender} from 'remotion';
import exo2 from './fonts/Exo2.ttf';
import jetbrains from './fonts/JetBrainsMono.ttf';
import orbitron from './fonts/Orbitron.ttf';

// The font files are in the repo (all SIL Open Font License, which allows use in a
// monetised video) and go through the bundler, so a render needs no internet.
// Loading starts the first time an Explainer mounts: the MusicVideo never loads them.
const FACES = [
  {family: 'Orbitron', url: orbitron, weight: '400 900'},
  {family: 'Exo 2', url: exo2, weight: '100 900'},
  {family: 'JetBrains Mono', url: jetbrains, weight: '100 800'},
];

let loading: Promise<unknown> | null = null;

const report = () => {
  const ctx = document.createElement('canvas').getContext('2d');
  if (!ctx) return;
  const width = (f: string) => {
    ctx.font = `700 60px ${f}`;
    return ctx.measureText('Kubernetes 0123 gQ').width;
  };
  for (const {family} of FACES) {
    const real = width(`"${family}", serif`) !== width('serif');
    console.log(`[explainer] FONT ${real ? 'OK' : 'FAIL'} ${family}`);
  }
};

/** True once all three faces are usable. Nothing is laid out or captured before that. */
export const useFonts = (): boolean => {
  const [handle] = useState(() => delayRender('Loading the explainer fonts'));
  const [ready, setReady] = useState(false);
  useEffect(() => {
    loading ??= Promise.all(FACES.map((f) => loadFont({...f, format: 'truetype'}))).then(report);
    loading.then(() => setReady(true)).catch((e) => cancelRender(e));
  }, []);
  useEffect(() => {
    if (ready) continueRender(handle);
  }, [ready, handle]);
  return ready;
};
