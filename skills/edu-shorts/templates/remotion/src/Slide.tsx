import React from 'react';
import {
  AbsoluteFill,
  Easing,
  interpolate,
  interpolateColors,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {timedWords} from './captions';
import {CLAMP, rise, smooth} from './motion';
import {SceneFor} from './scenes';
import {accentOf, type SlideData, SLIDES} from './storyboard';
import {CAPTION_TOP, COLORS, fitFont, LAYOUT, textWidthEm} from './theme';

// 슬라이드 끝 무음(gap) 안에서 퇴장 — 다음 내레이션과 겹치지 않음
const EXIT_FRAMES = 8;
const SHIFT_X = 56;
const CAPTION_TEXT_LEFT = 120;
const CAPTION_W = LAYOUT.contentW - CAPTION_TEXT_LEFT - 40;

const Highlight: React.FC<{
  text: string;
  color: string;
  progress: number;
}> = ({text, color, progress}) => (
  <span style={{position: 'relative', display: 'inline-block', color}}>
    <span
      style={{
        position: 'absolute',
        left: -8,
        right: -8,
        bottom: '0.08em',
        height: '0.32em',
        borderRadius: 8,
        background: color,
        opacity: 0.22,
        transform: `scaleX(${progress})`,
        transformOrigin: 'left center',
      }}
    />
    <span style={{position: 'relative'}}>{text}</span>
  </span>
);

const Caption: React.FC<{slide: SlideData}> = ({slide}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const words = timedWords(slide);
  const t = frame / fps;
  // 자막 카드 높이(232px) 안에 3줄까지 — 길면 글자를 줄인다
  const fontSize = fitFont([slide.narration], 38, 30, CAPTION_W * 3.1);

  return (
    <div
      style={{
        position: 'absolute',
        left: LAYOUT.marginX + CAPTION_TEXT_LEFT,
        top: CAPTION_TOP,
        width: CAPTION_W,
        height: LAYOUT.captionH,
        display: 'flex',
        alignItems: 'center',
        ...rise(frame, fps, 4, 20),
      }}
    >
      <div
        style={{
          fontSize,
          lineHeight: 1.42,
          fontWeight: 600,
          letterSpacing: '-0.01em',
          wordBreak: 'keep-all',
        }}
      >
        {words.map((word, i) => {
          const spoken = interpolate(t, [word.start - 0.04, word.start + 0.14], [0, 1], CLAMP);
          return (
            <React.Fragment key={i}>
              <span
                style={{
                  color: interpolateColors(spoken, [0, 1], [COLORS.mute, COLORS.text]),
                }}
              >
                {word.text}
              </span>
              {i < words.length - 1 ? ' ' : null}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};

export const Slide: React.FC<{slide: SlideData}> = ({slide}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const accent = accentOf(slide.index);
  const isLast = slide.index === SLIDES.length - 1;

  const enter = smooth(frame, fps);
  const exit = isLast
    ? 0
    : interpolate(frame, [slide.frames - EXIT_FRAMES, slide.frames - 1], [0, 1], {
        ...CLAMP,
        easing: Easing.in(Easing.cubic),
      });

  const underline = smooth(frame, fps, 18);
  const diagramIn = smooth(frame, fps, 10);

  const lines = slide.title.split('\n');
  const titleFont = fitFont(lines, LAYOUT.titleFont, LAYOUT.titleMinFont, LAYOUT.contentW);
  const subtitleFont = Math.min(38, Math.floor((LAYOUT.contentW - 24) / Math.max(1, textWidthEm(slide.subtitle))));

  const renderLine = (line: string) => {
    const at = slide.highlight ? line.indexOf(slide.highlight) : -1;
    if (at < 0) {
      return line;
    }
    return (
      <>
        {line.slice(0, at)}
        <Highlight text={slide.highlight} color={accent} progress={underline} />
        {line.slice(at + slide.highlight.length)}
      </>
    );
  };

  return (
    <AbsoluteFill
      style={{
        opacity: 1 - exit,
        transform: `translateX(${(1 - enter) * SHIFT_X - exit * SHIFT_X}px)`,
      }}
    >
      <div
        style={{
          position: 'absolute',
          left: LAYOUT.marginX,
          top: LAYOUT.headerTop,
          height: LAYOUT.headerH,
          padding: '0 24px',
          display: 'flex',
          alignItems: 'center',
          borderRadius: LAYOUT.headerH / 2,
          border: `2px solid ${accent}88`,
          background: `${accent}1F`,
          color: accent,
          fontSize: 26,
          fontWeight: 700,
          letterSpacing: '0.04em',
          ...rise(frame, fps, 0, 18),
        }}
      >
        {slide.tag}
      </div>

      <div
        style={{
          position: 'absolute',
          left: LAYOUT.marginX,
          top: LAYOUT.titleTop,
          width: LAYOUT.contentW,
          height: LAYOUT.subtitleTop - LAYOUT.titleTop - 16,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'flex-end',
          fontSize: titleFont,
          lineHeight: 1.24,
          fontWeight: 800,
          letterSpacing: '-0.02em',
          color: COLORS.text,
        }}
      >
        {lines.map((line, i) => (
          <div key={i} style={{whiteSpace: 'nowrap', ...rise(frame, fps, 3 + i * 5, 44)}}>
            {renderLine(line)}
          </div>
        ))}
      </div>

      <div
        style={{
          position: 'absolute',
          left: LAYOUT.marginX,
          top: LAYOUT.subtitleTop,
          width: LAYOUT.contentW,
          display: 'flex',
          alignItems: 'center',
          gap: 18,
          fontSize: subtitleFont,
          lineHeight: '48px',
          fontWeight: 600,
          color: COLORS.sub,
          whiteSpace: 'nowrap',
          ...rise(frame, fps, 14, 28),
        }}
      >
        <div style={{width: 6, height: 36, borderRadius: 3, background: accent, flexShrink: 0}} />
        {slide.subtitle}
      </div>

      <div
        style={{
          position: 'absolute',
          left: LAYOUT.marginX,
          top: LAYOUT.diagramTop,
          width: LAYOUT.contentW,
          height: LAYOUT.diagramH,
          borderRadius: 36,
          background: 'linear-gradient(180deg, rgba(30,41,59,0.78) 0%, rgba(15,23,42,0.78) 100%)',
          border: '1.5px solid rgba(148,163,184,0.18)',
          overflow: 'hidden',
          opacity: diagramIn,
          transform: `translateY(${(1 - diagramIn) * 36}px) scale(${0.96 + 0.04 * diagramIn})`,
        }}
      >
        <SceneFor slide={slide} accent={accent} />
      </div>

      <Caption slide={slide} />

      <div
        style={{
          position: 'absolute',
          right: 56,
          top: LAYOUT.safeBottom + 150,
          fontSize: 360,
          lineHeight: 1,
          fontWeight: 800,
          letterSpacing: '-0.04em',
          color: 'transparent',
          WebkitTextStroke: '2px rgba(148,163,184,0.16)',
          ...rise(frame, fps, 8, 60),
        }}
      >
        {String(slide.index + 1).padStart(2, '0')}
      </div>
    </AbsoluteFill>
  );
};
