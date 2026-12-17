import type {StoryboardSlide} from './storyboard';

// 단어 타임스탬프가 없을 때만 쓰는 글자 수 비례 근사용 상수
// - TTS 엔진·화자가 바뀌면 오차가 생길 수 있다(타임스탬프가 있으면 무시됨)
export const SPEECH_LEAD_SEC = 0.15;
export const SPEECH_TAIL_SEC = 0.35;
const COMMA_PAUSE_CHARS = 2.5;
const SENTENCE_PAUSE_CHARS = 6.5;

const proportionalStarts = (words: string[], audioDuration: number): number[] => {
  const weights = words.map((word, i) => {
    const chars = word.replace(/[.,?!'"]/g, '').length;
    const isLast = i === words.length - 1;
    const pause = isLast
      ? 0
      : /[.?!]$/.test(word)
        ? SENTENCE_PAUSE_CHARS
        : /,$/.test(word)
          ? COMMA_PAUSE_CHARS
          : 0;
    return chars + pause;
  });
  const total = weights.reduce((sum, w) => sum + w, 0) || 1;
  const secPerUnit = (audioDuration - SPEECH_LEAD_SEC - SPEECH_TAIL_SEC) / total;
  let cursor = 0;
  return weights.map((w) => {
    const start = SPEECH_LEAD_SEC + cursor * secPerUnit;
    cursor += w;
    return start;
  });
};

export type TimedWord = {text: string; start: number};

/**
 * 자막에 표시할 단어(띄어쓰기 단위)와 발화 시작 시각(초, 슬라이드 기준).
 * TTS 타임스탬프 단어를 띄어쓰기 단어에 순서대로 맞추고, 실패하면 비례 근사.
 */
export const timedWords = (slide: StoryboardSlide): TimedWord[] => {
  const words = slide.narration.trim().split(/\s+/);
  const ts = slide.words ?? [];
  if (ts.length > 0) {
    const norm = (s: string) => s.replace(/[\s.,?!'"“”‘’·…~()]/g, '');
    const out: TimedWord[] = [];
    let j = 0;
    for (const word of words) {
      const target = norm(word);
      // 이 띄어쓰기 단어를 덮는 타임스탬프 조각을 소비
      let acc = '';
      let start: number | null = null;
      while (j < ts.length && acc.length < target.length) {
        if (start === null) start = ts[j].start;
        acc += norm(ts[j].text);
        j++;
      }
      if (start === null) break;
      out.push({text: word, start});
    }
    if (out.length === words.length) return out;
  }
  const starts = proportionalStarts(words, slide.audioDuration);
  return words.map((text, i) => ({text, start: starts[i]}));
};

/** 발화 구간 [시작, 끝] (초, 슬라이드 기준) */
export const speechSpan = (slide: StoryboardSlide): [number, number] => {
  const ts = slide.words ?? [];
  if (ts.length > 0) return [ts[0].start, ts[ts.length - 1].end];
  return [SPEECH_LEAD_SEC, slide.audioDuration - SPEECH_TAIL_SEC];
};

/**
 * cue 단어가 발화되는 시각(초). 다이어그램 요소를 말하는 순간에 맞춰 등장시킬 때 쓴다.
 * cue 를 찾지 못하면 fallback 비율(발화 구간 기준)로 계산.
 */
export const cueTime = (slide: StoryboardSlide, cue: string | undefined, fallback: number): number => {
  const words = timedWords(slide);
  if (cue) {
    const hit = words.find((w) => w.text.includes(cue));
    if (hit) return hit.start;
  }
  const [a, b] = speechSpan(slide);
  return a + (b - a) * fallback;
};
