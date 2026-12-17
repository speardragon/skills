// macOS 한글 폰트 우선 — 웹폰트 로딩 없이 렌더해도 한글이 깨지지 않는다
export const FONT = "'Apple SD Gothic Neo', 'Pretendard', 'Noto Sans KR', sans-serif";
export const MONO = "'SF Mono', 'Menlo', 'D2Coding', monospace";

export const COLORS = {
  bg: '#0B1120',
  text: '#F1F5F9',
  sub: '#94A3B8',
  mute: '#64748B',
  line: '#334155',
  panel: '#1E293B',
  good: '#4ADE80',
  bad: '#F87171',
} as const;

// 슬라이드 강조색 순환(storyboard의 slide.accent 로 덮어쓸 수 있음)
export const PALETTE = ['#FDE047', '#FB923C', '#2DD4BF', '#A78BFA', '#60A5FA', '#F472B6'] as const;

// 단위 px (1080x1920 기준)
// - 핵심 콘텐츠는 safeTop~safeBottom 안에만 배치 — 밖은 쇼츠/릴스 UI가 덮는 영역
export const LAYOUT = {
  safeTop: 168,
  safeBottom: 1330,
  marginX: 72,
  contentW: 936,
  headerTop: 204,
  headerH: 52,
  titleTop: 300,
  titleFont: 82,
  titleMinFont: 64,
  subtitleTop: 528,
  diagramTop: 620,
  diagramH: 440,
  captionH: 232,
} as const;

export const CAPTION_TOP = LAYOUT.safeBottom - LAYOUT.captionH;

/** Apple SD Gothic Neo 기준 대략 폭(em) — scripts/shorts.py 의 text_width_em 과 같은 규칙 */
export const textWidthEm = (text: string) => {
  let w = 0;
  for (const ch of text) {
    if (ch === ' ') w += 0.28;
    else if (ch.charCodeAt(0) >= 0x1100) w += 0.92;
    else if ("il.,:;'!|".includes(ch)) w += 0.3;
    else if (/[A-Z@%&mwMW]/.test(ch)) w += 0.68;
    else w += 0.56;
  }
  return w;
};

/** 가장 긴 줄이 maxWidth 안에 들어오도록 글자 크기를 줄인다 */
export const fitFont = (lines: string[], base: number, min: number, maxWidth: number) => {
  const widest = Math.max(...lines.map(textWidthEm));
  return Math.max(min, Math.min(base, Math.floor(maxWidth / widest)));
};
