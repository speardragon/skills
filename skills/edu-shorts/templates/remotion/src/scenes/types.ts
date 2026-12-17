// script.json 의 slides[].diagram 형식. 모든 항목의 cue 는 "이 단어를 말할 때 등장"(내레이션 속 단어 일부).
// cue 가 없으면 발화 구간에 고르게 나눠 등장한다.

export type Cue = {cue?: string};

export type HookDiagram = {
  type: 'hook';
  /** 가운데 큰 아이콘(이모지 1개 권장) */
  emoji: string;
  /** 아이콘 주변에 떠오르는 키워드 칩 2~4개 */
  keywords?: Array<string | ({text: string} & Cue)>;
  /** 마지막에 등장하는 물음표·느낌표 배지 */
  badge?: string;
};

export type StepsDiagram = {
  type: 'steps';
  /** 2~4단계. icon 은 이모지 */
  items: Array<{label: string; icon?: string; note?: string} & Cue>;
};

export type CompareDiagram = {
  type: 'compare';
  left: {label: string; items: string[]; tone?: 'bad' | 'good' | 'neutral'} & Cue;
  right: {label: string; items: string[]; tone?: 'bad' | 'good' | 'neutral'} & Cue;
};

export type StatDiagram = {
  type: 'stat';
  value: number;
  from?: number;
  prefix?: string;
  suffix?: string;
  decimals?: number;
  label: string;
  /** 숫자 아래 막대 비교(선택, 2~4개) */
  bars?: Array<{label: string; value: number; highlight?: boolean}>;
} & Cue;

export type ChecklistDiagram = {
  type: 'checklist';
  items: Array<{text: string; done?: boolean} & Cue>;
};

export type CodeDiagram = {
  type: 'code';
  file?: string;
  lines: string[];
  /** 강조할 줄 번호(1부터) */
  highlight?: number[];
  /** 빨간 줄 → 초록 줄처럼 바뀌는 diff 표시: '-' 줄은 지워지고 '+' 줄이 들어온다 */
  diff?: boolean;
} & Cue;

export type CustomDiagram = {
  type: 'custom';
  /** src/scenes/custom/index.ts 의 CUSTOM_SCENES 키 */
  name: string;
  props?: Record<string, unknown>;
};

export type Diagram =
  | HookDiagram
  | StepsDiagram
  | CompareDiagram
  | StatDiagram
  | ChecklistDiagram
  | CodeDiagram
  | CustomDiagram;
