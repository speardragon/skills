import React from 'react';
import {Easing, interpolate, interpolateColors} from 'remotion';
import {bob, CLAMP, pop, rise, smooth} from '../motion';
import {COLORS, MONO} from '../theme';
import {Center, Emoji, PANEL_H, PANEL_W, type SceneProps, useCueFrames, useFrame} from './common';
import type {
  ChecklistDiagram,
  CodeDiagram,
  CompareDiagram,
  HookDiagram,
  StatDiagram,
  StepsDiagram,
} from './types';

const toneColor = (tone: 'bad' | 'good' | 'neutral' | undefined, accent: string) =>
  tone === 'bad' ? COLORS.bad : tone === 'good' ? COLORS.good : accent;

// ───────────── hook: 큰 아이콘 + 키워드 칩 ─────────────

const CHIP_SPOTS: ReadonlyArray<readonly [number, number]> = [
  [60, 70],
  [600, 56],
  [70, 318],
  [610, 304],
];

export const HookScene: React.FC<SceneProps & {d: HookDiagram}> = ({slide, accent, d}) => {
  const {frame, fps} = useFrame();
  const keywords = (d.keywords ?? []).slice(0, 4).map((k) => (typeof k === 'string' ? {text: k} : k));
  const cueFrames = useCueFrames(slide, keywords.map((k) => k.cue), [0.15, 0.6]);
  const iconIn = pop(frame, fps, 6);
  const [badgeAt] = useCueFrames(slide, [undefined], [0.8, 0.8]);
  const badgeIn = pop(frame, fps, badgeAt);
  const ring = (frame % 60) / 60;

  return (
    <>
      <Center>
        <div
          style={{
            position: 'relative',
            width: 240,
            height: 240,
            transform: `translateY(${bob(frame, 1, 6)}px) scale(${iconIn})`,
          }}
        >
          <div
            style={{
              position: 'absolute',
              inset: -40 - ring * 40,
              borderRadius: '50%',
              border: `3px solid ${accent}`,
              opacity: (1 - ring) * 0.35,
            }}
          />
          <div
            style={{
              position: 'absolute',
              inset: 0,
              borderRadius: '50%',
              background: `radial-gradient(circle, ${accent}55 0%, ${accent}10 60%, transparent 72%)`,
            }}
          />
          <Center>
            <Emoji char={d.emoji} size={150} />
          </Center>
          {d.badge ? (
            <div
              style={{
                position: 'absolute',
                right: -18,
                top: -10,
                minWidth: 76,
                height: 76,
                padding: '0 16px',
                borderRadius: 38,
                background: accent,
                color: COLORS.bg,
                fontSize: 48,
                fontWeight: 900,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                transform: `scale(${badgeIn}) rotate(${(1 - badgeIn) * -30}deg)`,
              }}
            >
              {d.badge}
            </div>
          ) : null}
        </div>
      </Center>
      {keywords.map((k, i) => {
        const [x, y] = CHIP_SPOTS[i];
        const p = pop(frame, fps, cueFrames[i]);
        return (
          <div
            key={k.text}
            style={{
              position: 'absolute',
              left: x,
              top: y + bob(frame, i + 3, 5),
              height: 62,
              padding: '0 26px',
              borderRadius: 31,
              background: 'rgba(15,23,42,0.9)',
              border: `2px solid ${accent}`,
              color: COLORS.text,
              fontSize: 30,
              fontWeight: 700,
              display: 'flex',
              alignItems: 'center',
              whiteSpace: 'nowrap',
              opacity: Math.min(1, p * 1.4),
              transform: `scale(${p})`,
            }}
          >
            {k.text}
          </div>
        );
      })}
    </>
  );
};

// ───────────── steps: 단계 흐름 ─────────────

export const StepsScene: React.FC<SceneProps & {d: StepsDiagram}> = ({slide, accent, d}) => {
  const {frame, fps} = useFrame();
  const items = d.items.slice(0, 4);
  const n = items.length;
  const cueFrames = useCueFrames(slide, items.map((it) => it.cue));
  const GAP = 56;
  const PAD = 36;
  const boxW = (PANEL_W - PAD * 2 - GAP * (n - 1)) / n;
  const boxH = 300;
  const top = (PANEL_H - boxH) / 2;
  const activeIdx = cueFrames.filter((f) => frame >= f).length - 1;

  return (
    <>
      {items.map((it, i) => {
        const x = PAD + i * (boxW + GAP);
        const p = pop(frame, fps, cueFrames[i]);
        const active = i === activeIdx;
        const done = i < activeIdx;
        const border = active ? accent : done ? `${accent}66` : 'rgba(148,163,184,0.25)';
        return (
          <React.Fragment key={i}>
            {i > 0 ? (
              <svg
                style={{position: 'absolute', left: x - GAP, top: PANEL_H / 2 - 20}}
                width={GAP}
                height={40}
                viewBox={`0 0 ${GAP} 40`}
              >
                {(() => {
                  const draw = interpolate(frame, [cueFrames[i] - 8, cueFrames[i] + 4], [0, 1], CLAMP);
                  return (
                    <g opacity={draw}>
                      <line
                        x1={8}
                        y1={20}
                        x2={8 + (GAP - 24) * draw}
                        y2={20}
                        stroke={accent}
                        strokeWidth={5}
                        strokeLinecap="round"
                      />
                      <path d={`M ${GAP - 20} 10 L ${GAP - 8} 20 L ${GAP - 20} 30`} fill="none" stroke={accent} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" opacity={draw >= 1 ? 1 : 0} />
                    </g>
                  );
                })()}
              </svg>
            ) : null}
            <div
              style={{
                position: 'absolute',
                left: x,
                top,
                width: boxW,
                height: boxH,
                borderRadius: 28,
                background: active ? `${accent}1A` : 'rgba(15,23,42,0.72)',
                border: `3px solid ${border}`,
                boxShadow: active ? `0 0 40px ${accent}33` : 'none',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 14,
                padding: '0 14px',
                textAlign: 'center',
                opacity: Math.min(1, p * 1.3),
                transform: `translateY(${(1 - p) * 30}px) scale(${0.9 + 0.1 * p})`,
              }}
            >
              <div
                style={{
                  fontSize: 22,
                  fontWeight: 800,
                  color: active || done ? accent : COLORS.mute,
                  letterSpacing: '0.08em',
                }}
              >
                {String(i + 1).padStart(2, '0')}
              </div>
              {it.icon ? <Emoji char={it.icon} size={n >= 4 ? 64 : 80} /> : null}
              <div
                style={{
                  fontSize: n >= 4 ? 28 : 32,
                  fontWeight: 800,
                  color: COLORS.text,
                  lineHeight: 1.25,
                  wordBreak: 'keep-all',
                }}
              >
                {it.label}
              </div>
              {it.note ? (
                <div style={{fontSize: n >= 4 ? 21 : 23, fontWeight: 600, color: COLORS.sub, lineHeight: 1.3, wordBreak: 'keep-all'}}>
                  {it.note}
                </div>
              ) : null}
            </div>
          </React.Fragment>
        );
      })}
    </>
  );
};

// ───────────── compare: 좌우 비교 ─────────────

export const CompareScene: React.FC<SceneProps & {d: CompareDiagram}> = ({slide, accent, d}) => {
  const {frame, fps} = useFrame();
  const [leftAt, rightAt] = useCueFrames(slide, [d.left.cue, d.right.cue], [0.05, 0.5]);
  const vsIn = pop(frame, fps, rightAt - 6);
  const sides = [
    {...d.left, at: leftAt, x: 36},
    {...d.right, at: rightAt, x: PANEL_W / 2 + 22},
  ];
  const colW = PANEL_W / 2 - 58;

  return (
    <>
      {sides.map((s, si) => {
        const color = toneColor(s.tone, accent);
        const p = smooth(frame, fps, s.at);
        return (
          <div
            key={si}
            style={{
              position: 'absolute',
              left: s.x,
              top: 36,
              width: colW,
              height: PANEL_H - 72,
              borderRadius: 26,
              background: `${color}12`,
              border: `2.5px solid ${color}66`,
              padding: '26px 26px',
              opacity: p,
              transform: `translateY(${(1 - p) * 30}px)`,
            }}
          >
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                height: 50,
                padding: '0 20px',
                borderRadius: 25,
                background: color,
                color: COLORS.bg,
                fontSize: 27,
                fontWeight: 800,
                whiteSpace: 'nowrap',
              }}
            >
              {s.label}
            </div>
            <div style={{marginTop: 22, display: 'flex', flexDirection: 'column', gap: 16}}>
              {s.items.slice(0, 4).map((item, i) => (
                <div
                  key={i}
                  style={{
                    display: 'flex',
                    gap: 12,
                    fontSize: 28,
                    fontWeight: 650,
                    lineHeight: 1.3,
                    color: COLORS.text,
                    wordBreak: 'keep-all',
                    ...rise(frame, fps, s.at + 6 + i * 5, 18),
                  }}
                >
                  <span style={{color, fontWeight: 900}}>{s.tone === 'bad' ? '✕' : s.tone === 'good' ? '✓' : '•'}</span>
                  <span>{item}</span>
                </div>
              ))}
            </div>
          </div>
        );
      })}
      <div
        style={{
          position: 'absolute',
          left: PANEL_W / 2 - 38,
          top: PANEL_H / 2 - 38,
          width: 76,
          height: 76,
          borderRadius: 38,
          background: COLORS.bg,
          border: `3px solid ${accent}`,
          color: accent,
          fontSize: 28,
          fontWeight: 900,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          transform: `scale(${vsIn})`,
        }}
      >
        VS
      </div>
    </>
  );
};

// ───────────── stat: 숫자 카운트업 + 막대 ─────────────

export const StatScene: React.FC<SceneProps & {d: StatDiagram}> = ({slide, accent, d}) => {
  const {frame, fps} = useFrame();
  const [at] = useCueFrames(slide, [d.cue], [0.1, 0.1]);
  const count = interpolate(frame, [at, at + 36], [d.from ?? 0, d.value], {
    ...CLAMP,
    easing: Easing.out(Easing.cubic),
  });
  const numIn = smooth(frame, fps, at - 4);
  const bars = (d.bars ?? []).slice(0, 4);
  const maxBar = Math.max(1, ...bars.map((b) => b.value));
  const hasBars = bars.length > 0;
  const fmt = count.toLocaleString('ko-KR', {
    minimumFractionDigits: d.decimals ?? 0,
    maximumFractionDigits: d.decimals ?? 0,
  });

  return (
    <>
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: hasBars ? 34 : 96,
          textAlign: 'center',
          opacity: numIn,
          transform: `scale(${0.85 + 0.15 * numIn})`,
        }}
      >
        <div style={{fontSize: hasBars ? 124 : 168, fontWeight: 900, color: accent, letterSpacing: '-0.03em', lineHeight: 1, fontVariantNumeric: 'tabular-nums'}}>
          {d.prefix ?? ''}
          {fmt}
          <span style={{fontSize: '0.42em', marginLeft: 6}}>{d.suffix ?? ''}</span>
        </div>
        <div style={{marginTop: 14, fontSize: 30, fontWeight: 700, color: COLORS.sub}}>{d.label}</div>
      </div>
      {bars.map((b, i) => {
        const grow = smooth(frame, fps, at + 20 + i * 6);
        const color = b.highlight ? accent : COLORS.mute;
        return (
          <div key={i} style={{position: 'absolute', left: 60, right: 60, top: 248 + i * 46, height: 34, display: 'flex', alignItems: 'center', gap: 16}}>
            <div style={{width: 190, fontSize: 24, fontWeight: 700, color: b.highlight ? COLORS.text : COLORS.sub, textAlign: 'right', whiteSpace: 'nowrap'}}>
              {b.label}
            </div>
            <div style={{flex: 1, height: 26, borderRadius: 13, background: 'rgba(148,163,184,0.14)', overflow: 'hidden'}}>
              <div style={{width: `${(b.value / maxBar) * 100 * grow}%`, height: '100%', borderRadius: 13, background: color}} />
            </div>
            <div style={{width: 90, fontSize: 24, fontWeight: 800, color, fontVariantNumeric: 'tabular-nums'}}>
              {Math.round(b.value * grow).toLocaleString('ko-KR')}
            </div>
          </div>
        );
      })}
    </>
  );
};

// ───────────── checklist ─────────────

export const ChecklistScene: React.FC<SceneProps & {d: ChecklistDiagram}> = ({slide, accent, d}) => {
  const {frame, fps} = useFrame();
  const items = d.items.slice(0, 5);
  const cueFrames = useCueFrames(slide, items.map((it) => it.cue));
  const rowH = Math.min(84, (PANEL_H - 60) / items.length);
  const top = (PANEL_H - rowH * items.length) / 2;

  return (
    <>
      {items.map((it, i) => {
        const appear = rise(frame, fps, Math.max(0, cueFrames[i] - 10), 20);
        const check = smooth(frame, fps, cueFrames[i]);
        const done = it.done !== false;
        const color = done ? accent : COLORS.bad;
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: 56,
              right: 56,
              top: top + i * rowH,
              height: rowH,
              display: 'flex',
              alignItems: 'center',
              gap: 22,
              ...appear,
            }}
          >
            <svg width={48} height={48} viewBox="0 0 48 48" style={{flexShrink: 0}}>
              <circle cx={24} cy={24} r={21} fill={interpolateColors(check, [0, 1], ['rgba(0,0,0,0)', color])} stroke={color} strokeWidth={3} />
              {done ? (
                <path d="M 14 25 L 21 32 L 35 17" fill="none" stroke={COLORS.bg} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={34} strokeDashoffset={34 * (1 - check)} />
              ) : (
                <path d="M 16 16 L 32 32 M 32 16 L 16 32" fill="none" stroke={COLORS.bg} strokeWidth={5} strokeLinecap="round" opacity={check} />
              )}
            </svg>
            <div style={{fontSize: 36, fontWeight: 700, color: interpolateColors(check, [0, 1], [COLORS.sub, COLORS.text]), wordBreak: 'keep-all', lineHeight: 1.25}}>
              {it.text}
            </div>
          </div>
        );
      })}
    </>
  );
};

// ───────────── code: 코드 + 줄 강조 / diff ─────────────

export const CodeScene: React.FC<SceneProps & {d: CodeDiagram}> = ({slide, accent, d}) => {
  const {frame, fps} = useFrame();
  const [at] = useCueFrames(slide, [d.cue], [0.45, 0.45]);
  const lines = d.lines.slice(0, 10);
  const hl = new Set(d.highlight ?? []);
  const change = smooth(frame, fps, at);
  const LINE_H = Math.min(40, (PANEL_H - 110) / Math.max(1, lines.length));
  const longest = Math.max(...lines.map((l) => l.length), 1);
  const fontSize = Math.min(26, Math.floor((PANEL_W - 150) / (longest * 0.61)));
  let lineNo = 0;

  return (
    <div style={{position: 'absolute', inset: 0, fontFamily: MONO}}>
      <div style={{height: 64, display: 'flex', alignItems: 'center', gap: 10, padding: '0 28px', borderBottom: '1.5px solid rgba(148,163,184,0.15)'}}>
        {['#F87171', '#FBBF24', '#4ADE80'].map((c) => (
          <div key={c} style={{width: 14, height: 14, borderRadius: 7, background: c, opacity: 0.8}} />
        ))}
        <div style={{marginLeft: 14, fontSize: 22, color: COLORS.sub, fontWeight: 600}}>{d.file ?? ''}</div>
      </div>
      <div style={{height: PANEL_H - 64, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
        {lines.map((raw, i) => {
          const isDel = !!d.diff && raw.startsWith('-');
          const isAdd = !!d.diff && raw.startsWith('+');
          const text = d.diff && (isDel || isAdd || raw.startsWith(' ')) ? raw.slice(1) : raw;
          // 지운 줄은 접지 않고 취소선으로 남겨 '전 → 후'가 함께 보이게 한다
          const scale = isAdd ? change : 1;
          if (!isDel) lineNo += isAdd ? (change > 0.5 ? 1 : 0) : 1;
          const showNo = isDel ? '' : isAdd && change <= 0.5 ? '' : String(lineNo);
          const lit = hl.has(i + 1) ? interpolate(frame, [at - 4, at + 8], [0, 1], CLAMP) : 0;
          const bg = isDel ? `rgba(248,113,113,${0.2 - 0.1 * change})` : isAdd ? `rgba(74,222,128,${0.16 * change})` : `${accent}${Math.round(lit * 0x26).toString(16).padStart(2, '0')}`;
          return (
            <div
              key={i}
              style={{
                height: LINE_H * scale,
                overflow: 'hidden',
                display: 'flex',
                alignItems: 'center',
                background: bg,
                borderLeft: `5px solid ${isDel ? COLORS.bad : isAdd ? COLORS.good : lit > 0 ? accent : 'transparent'}`,
                opacity: (isDel ? 1 - change * 0.45 : 1) * Math.min(1, scale * 2),
                ...rise(frame, fps, 8 + i * 2, 12),
              }}
            >
              <div style={{width: 64, textAlign: 'right', paddingRight: 18, fontSize: fontSize * 0.85, color: COLORS.mute}}>{showNo}</div>
              <div style={{width: 22, fontSize, color: isDel ? COLORS.bad : COLORS.good, fontWeight: 800}}>{isDel ? '−' : isAdd ? '+' : ''}</div>
              <pre style={{margin: 0, fontFamily: MONO, fontSize, color: isDel ? '#FCA5A5' : COLORS.text, whiteSpace: 'pre', textDecoration: isDel && change > 0.3 ? 'line-through' : 'none'}}>
                {text}
              </pre>
            </div>
          );
        })}
      </div>
    </div>
  );
};
