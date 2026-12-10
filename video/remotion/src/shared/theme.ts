// The look of the catdevtech explainers, in one place. Components never carry a hex
// value, a font name or a size of their own (`npm run lint:theme` checks the hex part).
//
// BRAND   = taken from catdevtech.net's stylesheet, by way of the brand guide.
// DEFAULT = picked by Opus for the first pilot; Paul may change it here.

export const color = {
  bg: '#030C13', // BRAND: darkest, the site's navbar and icon background
  panel: '#252F38', // BRAND: dark blue-gray, the site's code background
  line: '#4B5862', // BRAND: medium gray
  muted: '#AEB1B5', // BRAND: light gray
  text: '#DBD3C8', // BRAND: light beige (the site's page background; here, the text)
  white: '#FFFFFF', // BRAND: sparingly, the one strongest thing in a scene
  accent: '#5CC8E6', // DEFAULT: the brand has no accent colour
  ok: '#3FB27F', // DEFAULT
  warn: '#E0A458', // DEFAULT
  bad: '#E5574F', // DEFAULT
} as const;

/** A theme colour at some opacity. */
export const alpha = (hex: string, a: number): string => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
};

// JetBrains Mono backs up the other two for glyphs they lack (arrows, ≤), so a label
// like "Machines → pods" draws the same on every machine.
export const font = {
  heading: '"Orbitron", "JetBrains Mono", sans-serif', // BRAND: 700, uppercase
  body: '"Exo 2", "JetBrains Mono", sans-serif', // BRAND: 400 and 500
  mono: '"JetBrains Mono", monospace', // DEFAULT: the brand has no monospace face
} as const;

/** Font sizes in px at 1920x1080. 26 is the floor; only source tags go under it. */
export const size = {
  counter: 160,
  title: 96,
  outro: 56,
  heading: 44,
  subtitle: 40,
  callout: 36,
  label: 32,
  code: 30,
  small: 26,
  source: 22,
} as const;

export const tracking = {heading: '0.04em', body: '0.01em'} as const;

/** Distances in px. */
export const space = {
  xs: 8, sm: 12, md: 16, lg: 24, xl: 40,
  safe: 96, // the frame's safe margin
  cols: 12, rows: 6, // the layout grid inside it
  gutter: 24,
} as const;

export const radius = {sm: 8, md: 12, lg: 16, xl: 24} as const;
export const stroke = {thin: 2, link: 3, bar: 6} as const;
export const frameSize = {width: 1920, height: 1080} as const;

/** Seconds, unless named otherwise. Calm: fades and small slides, no bounces. */
export const motion = {
  enter: 0.4,
  stagger: 0.12,
  crossfade: 0.4,
  focus: 0.8,
  draw: 0.6, // borders and links drawing on
  slidePx: 16,
  highlightRamp: 0.4,
  highlightHold: 2, // a highlight with no `until`
  fill: 0.8, // a capacity bar filling
  loop: 2, // one turn of an Operator's ring
  packetEvery: 1.2,
  packetTravel: 1.6,
  codeLine: 0.15,
  codeChar: 0.025,
  sourceHold: 6, // how long source tags stay up
} as const;
