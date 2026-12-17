import React from 'react';
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {speechSpan} from './captions';
import {CLAMP, rise} from './motion';
import {accentAt, FOOTER, slideAt, SLIDES} from './storyboard';
import {CAPTION_TOP, COLORS, LAYOUT} from './theme';

const pad2 = (n: number) => String(n).padStart(2, '0');

const GRID_LINE = 'rgba(148,163,184,0.045)';

export const Background: React.FC = () => {
  const frame = useCurrentFrame();
  const accent = accentAt(frame);
  return (
    <AbsoluteFill
      style={{
        background:
          'linear-gradient(180deg, #111A2E 0%, #0B1120 52%, #080D19 100%)',
      }}
    >
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${GRID_LINE} 1px, transparent 1px), linear-gradient(90deg, ${GRID_LINE} 1px, transparent 1px)`,
          backgroundSize: '72px 72px',
        }}
      />
      <div
        style={{
          position: 'absolute',
          width: 1000,
          height: 1000,
          left: 440 + Math.sin(frame / 80) * 40,
          top: -360 + Math.cos(frame / 95) * 30,
          borderRadius: '50%',
          background: `radial-gradient(circle, ${accent} 0%, transparent 62%)`,
          opacity: 0.13,
        }}
      />
      <div
        style={{
          position: 'absolute',
          width: 900,
          height: 900,
          left: -480 + Math.cos(frame / 70) * 30,
          top: 1240,
          borderRadius: '50%',
          background: `radial-gradient(circle, ${accent} 0%, transparent 62%)`,
          opacity: 0.07,
        }}
      />
    </AbsoluteFill>
  );
};

export const ProgressBar: React.FC = () => {
  const frame = useCurrentFrame();
  const accent = accentAt(frame);
  return (
    <div
      style={{
        position: 'absolute',
        left: LAYOUT.marginX,
        top: LAYOUT.safeTop,
        width: LAYOUT.contentW,
        height: 8,
        display: 'flex',
        gap: 10,
      }}
    >
      {SLIDES.map((s) => {
        const p = interpolate(frame, [s.from, s.from + s.frames], [0, 1], CLAMP);
        return (
          <div
            key={s.id}
            style={{
              flex: s.frames,
              borderRadius: 4,
              background: 'rgba(148,163,184,0.22)',
              overflow: 'hidden',
            }}
          >
            <div
              style={{
                width: `${p * 100}%`,
                height: '100%',
                borderRadius: 4,
                background: p >= 1 ? COLORS.text : accent,
              }}
            />
          </div>
        );
      })}
    </div>
  );
};

export const SlideCounter: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const active = slideAt(frame);
  return (
    <div
      style={{
        position: 'absolute',
        right: LAYOUT.marginX,
        top: LAYOUT.headerTop,
        height: LAYOUT.headerH,
        display: 'flex',
        alignItems: 'baseline',
        gap: 10,
        lineHeight: `${LAYOUT.headerH}px`,
        fontVariantNumeric: 'tabular-nums',
      }}
    >
      <span
        style={{
          display: 'inline-block',
          fontSize: 46,
          fontWeight: 800,
          color: COLORS.text,
          ...rise(frame - active.from, fps, 0, 18),
        }}
      >
        {pad2(active.index + 1)}
      </span>
      <span style={{fontSize: 28, fontWeight: 600, color: COLORS.mute}}>
        / {pad2(SLIDES.length)}
      </span>
    </div>
  );
};

const EQ_BARS = [0, 1, 2, 3];

export const CaptionShell: React.FC = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const accent = accentAt(frame);
  const active = slideAt(frame);
  const t = (frame - active.from) / fps;
  const [speechStart, speechEnd] = speechSpan(active);
  const speaking = interpolate(
    t,
    [speechStart - 0.1, speechStart + 0.1, speechEnd, speechEnd + 0.2],
    [0, 1, 1, 0],
    CLAMP,
  );

  return (
    <div
      style={{
        position: 'absolute',
        left: LAYOUT.marginX,
        top: CAPTION_TOP,
        width: LAYOUT.contentW,
        height: LAYOUT.captionH,
        borderRadius: 32,
        background: 'rgba(15,23,42,0.82)',
        border: '1.5px solid rgba(148,163,184,0.2)',
        boxShadow: '0 24px 60px rgba(0,0,0,0.35)',
      }}
    >
      <div
        style={{
          position: 'absolute',
          left: 40,
          top: 0,
          bottom: 0,
          width: 50,
          display: 'flex',
          alignItems: 'center',
          gap: 6,
        }}
      >
        {EQ_BARS.map((i) => {
          const wave = Math.abs(
            Math.sin(frame * 0.42 + i * 1.7) * Math.cos(frame * 0.13 + i),
          );
          return (
            <div
              key={i}
              style={{
                width: 8,
                height: 10 + speaking * (10 + 34 * wave),
                borderRadius: 4,
                background: accent,
              }}
            />
          );
        })}
      </div>
    </div>
  );
};

/** 안전영역 아래 장식 — 쇼츠 UI에 가려져도 무방한 정보만 */
export const Footer: React.FC = () => (
  <div
    style={{
      position: 'absolute',
      left: LAYOUT.marginX,
      top: LAYOUT.safeBottom + 76,
      display: 'flex',
      alignItems: 'center',
      gap: 18,
      fontSize: 26,
      fontWeight: 600,
      color: COLORS.mute,
    }}
  >
    <div style={{width: 44, height: 3, borderRadius: 2, background: COLORS.mute}} />
    {FOOTER}
  </div>
);

/** 스틸 검증용 안전영역 가이드(--props '{"guides":true}') — 렌더 영상에는 나오지 않음 */
export const Guides: React.FC = () => (
  <AbsoluteFill style={{pointerEvents: 'none'}}>
    {[LAYOUT.safeTop, LAYOUT.safeBottom].map((y) => (
      <div
        key={y}
        style={{position: 'absolute', left: 0, right: 0, top: y, height: 2, background: '#EF4444'}}
      />
    ))}
    {[LAYOUT.marginX, LAYOUT.marginX + LAYOUT.contentW].map((x) => (
      <div
        key={x}
        style={{position: 'absolute', top: 0, bottom: 0, left: x, width: 2, background: 'rgba(239,68,68,0.5)'}}
      />
    ))}
    <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: LAYOUT.safeTop, background: 'rgba(239,68,68,0.12)'}} />
    <div style={{position: 'absolute', left: 0, right: 0, top: LAYOUT.safeBottom, bottom: 0, background: 'rgba(239,68,68,0.12)'}} />
  </AbsoluteFill>
);
