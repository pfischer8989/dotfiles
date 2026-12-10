// What an episode may ask of each component. This file is the contract: the README's
// catalogue is generated from it (`npm run docs`) and every episode is type-checked
// against it (`explainer.py check`).

/** A moment, tied to the narration: "B05", "B05+1.5", "B05@40%", "B05$", "B05$-0.5", "S03". */
export type Cue = string;

/** The opening card, or any full-frame title. Fills its cell.
 * @example {"id": "t1", "type": "TitleCard", "enter": "B03", "props": {"title": "Hosted Control Planes"}}
 * @still The title with the accent rule drawn under it. */
export type TitleCardProps = {
  title: string;
  subtitle?: string;
  /** A small line above the title, e.g. a product version. */
  eyebrow?: string;
};

/** A cluster: a big labelled frame that holds Nodes, Namespaces and Pods. Fills its cell.
 * @example {"id": "mgmt", "type": "Cluster", "place": {"col": 1, "row": 1, "w": 8, "h": 6}, "enter": "B07", "props": {"label": "Management cluster", "kind": "management"}, "children": []}
 * @still The finished frame, its label, and whichever children have entered. */
export type ClusterProps = {
  label: string;
  /** Border: management = accent, hosted = beige, standalone = grey, cloud = dashed grey. */
  kind: 'management' | 'hosted' | 'standalone' | 'cloud';
  /** Text of the small chip. Default: none. */
  chip?: string;
  /** How children flow. Default "row" (wrapping). */
  flow?: 'row' | 'column';
};

/** A machine. Holds Pods. Fills its cell, or shares its parent's space.
 * @example {"id": "n1", "type": "Node", "enter": "B05", "props": {"label": "Node 1", "role": "worker", "capacity": {"used": 0.7, "label": "pods"}}}
 * @still The box with its bar filled. */
export type NodeProps = {
  label: string;
  /** "control-plane", "worker", "infra", or another short word: shown as a chip. */
  role?: string;
  /** A bar along the bottom; used runs 0 to 1 and turns amber above 0.8. */
  capacity?: {used: number; label?: string};
  badges?: string[];
  flow?: 'row' | 'column';
};

/** A namespace: a dashed frame around Pods. Fills its cell, or shares its parent's space.
 * @example {"id": "ns", "type": "Namespace", "enter": "B08", "props": {"name": "clusters-demo"}, "children": [{"id": "etcd", "type": "Pod", "enter": "B08+1", "props": {"name": "etcd"}}]}
 * @still The finished dashed frame with its name on the top edge. */
export type NamespaceProps = {
  name: string;
  flow?: 'row' | 'column';
};

/** One pod.
 * @example {"id": "api", "type": "Pod", "enter": "B12+3", "props": {"name": "kube-apiserver", "replicas": 3, "badges": ["konnectivity-server"]}}
 * @still The pill with its state dot, badges and replica count. */
export type PodProps = {
  name: string;
  /** Default "running". */
  state?: 'pending' | 'running' | 'failed';
  /** State changes over time, in order. */
  stateAt?: {at: Cue; state: 'pending' | 'running' | 'failed'}[];
  /** Draws a stack with "×N". */
  replicas?: number;
  /** Small chips on the top edge: "PVC", a sidecar's name. */
  badges?: string[];
};

/** A Kubernetes resource as a card, or (variant "platform") a compact card for a row of choices.
 * @example {"id": "hc", "type": "ResourceCard", "enter": "B09+2", "props": {"kind": "HostedCluster", "name": "demo", "fields": [{"k": "release", "v": "5.0", "highlight": true, "at": "B09+4"}]}}
 * @still The whole card; a highlighted field has its wash once its cue has passed. */
export type ResourceCardProps = {
  /** resource: the API kind, in a chip. platform: the card's title. */
  kind: string;
  /** resource: the object's name. platform: the line under the title. */
  name?: string;
  /** `at` is when a highlighted field lights up; default: with the card. */
  fields?: {k: string; v: string; highlight?: boolean; at?: Cue}[];
  /** Default "resource". Five platform cards in a `layout: "row"` scene make a platform row. */
  variant?: 'resource' | 'platform';
  badge?: string;
};

/** An operator: a ring that keeps turning and pulses what it reconciles, in order.
 * @example {"id": "cpo", "type": "Operator", "enter": "B11+6", "props": {"name": "Control Plane Operator", "reconciles": ["api", "etcd"]}}
 * @still The ring, its name, and thin dashed lines to its targets. */
export type OperatorProps = {
  name: string;
  /** Element ids. */
  reconciles: string[];
  /** Default true. */
  loop?: boolean;
  /** When the loop starts. Default: when the operator enters. */
  loopAt?: Cue;
};

/** An arrow between two elements. Needs no `place`.
 * @example {"id": "l1", "type": "Link", "enter": "B20+3", "props": {"from": "agent", "to": "api", "style": "reverse-tunnel", "label": "dials out", "dialAt": "B20+4", "flowAt": "B20@60%"}}
 * @still The line fully drawn. A reverse tunnel is solid once its dial has landed. */
export type LinkProps = {
  from: string;
  to: string;
  label?: string;
  /** Default "solid". reverse-tunnel: `from` dials `to`, then traffic comes back the other way. */
  style?: 'solid' | 'dashed' | 'reverse-tunnel';
  /** Dots that travel along the line; a number is seconds between them. Default false (true for reverse-tunnel). */
  packets?: boolean | number;
  /** Which way packets and arrowheads point. Default "forward". */
  direction?: 'forward' | 'reverse' | 'both';
  /** reverse-tunnel: when the dial goes out. Default: just after the line is drawn. */
  dialAt?: Cue;
  /** When packets start. Default: just after the line (or the dial). */
  flowAt?: Cue;
  /** Where the label sits along the line, 0 to 1. Default 0.5. */
  labelAt?: number;
};

/** Two columns, revealed item by item. Fills its cell. At most 6 items a side.
 * @example {"id": "cmp", "type": "Compare", "enter": "B02", "props": {"left": {"heading": "Before", "items": [{"text": "Machines", "at": "B02+1"}]}, "right": {"heading": "After", "items": [{"text": "Pods", "at": "B02+4"}]}, "divider": "arrow", "emphasis": "right"}}
 * @still Both headings, and the items whose cues have passed. */
export type CompareProps = {
  left: CompareSide;
  right: CompareSide;
  /** Default "vs". */
  divider?: 'vs' | 'arrow';
  /** The side that gets the accent. */
  emphasis?: 'left' | 'right';
};
export type CompareSide = {heading: string; items: {text: string; at: Cue}[]};

/** A big number that counts.
 * @example {"id": "n", "type": "Counter", "enter": "B25+8", "props": {"from": 0, "to": 78, "unit": "pods", "startAt": "B25+8", "endAt": "B25+9.5"}}
 * @still The number at that moment; its space is always the final width. */
export type CounterProps = {
  from: number;
  to: number;
  unit?: string;
  /** A small line above the number. */
  label?: string;
  startAt: Cue;
  endAt: Cue;
  /** Default "int". */
  format?: 'int' | '1dp';
};

/** Ordered steps, one active at a time. Fills its cell.
 * @example {"id": "st", "type": "Steps", "place": {"col": 1, "row": 1, "w": 12, "h": 2}, "enter": "B15", "props": {"items": [{"text": "ignition", "at": "B16"}, {"text": "kubelet", "at": "B16+8"}, {"text": "join", "at": "B17"}]}}
 * @still Past steps ticked, the active one large, later ones faint. */
export type StepsProps = {
  items: {text: string; at: Cue}[];
  /** Default "horizontal". */
  orientation?: 'horizontal' | 'vertical';
};

/** Code or a command. At most 10 lines of 60 columns.
 * @example {"id": "code", "type": "CodeBlock", "enter": "B21", "props": {"language": "bash", "code": "kubectl logs my-pod", "highlight": [{"lines": [1], "at": "B21+2"}]}}
 * @still Every line whose turn has come; highlighted lines have the accent bar. */
export type CodeBlockProps = {
  code: string;
  /** A label only; there's no syntax colouring. */
  language?: string;
  title?: string;
  /** Lines count from 1. Without `until` the highlight stays. */
  highlight?: {lines: number[]; at: Cue; until?: Cue}[];
  /** Default "lines". */
  reveal?: 'lines' | 'type' | 'none';
};

/** A short statement on a card, optionally pointing at an element.
 * @example {"id": "c1", "type": "Callout", "enter": "B08+3", "props": {"text": "Control plane: pods. Workers: elsewhere.", "kind": "point"}, "place": {"col": 9, "row": 6, "w": 4, "h": 1}}
 * @still The card, with its leader line if it has an anchor. */
export type CalloutProps = {
  text: string;
  kind: 'point' | 'warning' | 'note';
  /** An element id to point at. With no `place`, the card sits beside it. */
  anchor?: string;
  /** Which side of the anchor. Default "right". */
  side?: 'left' | 'right' | 'top' | 'bottom';
};

/** Zooms the scene onto one or more elements and dims the rest. Needs no `place`.
 * @example {"id": "f1", "type": "Focus", "enter": "B05+6", "props": {"target": "n1", "until": "B05$"}}
 * @still The zoomed frame. Outside its window it draws nothing. */
export type FocusProps = {
  /** An element id, or several. */
  target: string | string[];
  /** Default 1.6, reduced if the target wouldn't fit. */
  scale?: number;
  /** Opacity of everything else. Default 0.25. */
  dim?: number;
  /** When it zooms back out. Default: the element's exit. */
  until?: Cue;
};

/** The closing summary. Fills its cell.
 * @example {"id": "out", "type": "Outro", "enter": "B32", "props": {"lines": [{"text": "A control plane is a workload", "at": "B32+1"}]}}
 * @still The lines whose cues have passed, the sources, and the wordmark. */
export type OutroProps = {
  lines: {text: string; at: Cue}[];
  sources?: Source[];
  /** Off unless the approved script's outro has it. */
  footnote?: string;
  /** "catdevtech" in plain text at the bottom. Default true. */
  wordmark?: boolean;
};

/** Rendered from a scene's `sources`, bottom left; not an element you place.
 * @example {"publisher": "HyperShift docs", "title": "Architecture"}
 * @still The tag, for the scene's first 6 seconds. */
export type SourceTagProps = Source;
export type Source = {publisher: string; title: string};

export type PropsByType = {
  TitleCard: TitleCardProps;
  Cluster: ClusterProps;
  Node: NodeProps;
  Namespace: NamespaceProps;
  Pod: PodProps;
  ResourceCard: ResourceCardProps;
  Operator: OperatorProps;
  Link: LinkProps;
  Compare: CompareProps;
  Counter: CounterProps;
  Steps: StepsProps;
  CodeBlock: CodeBlockProps;
  Callout: CalloutProps;
  Focus: FocusProps;
  Outro: OutroProps;
};
