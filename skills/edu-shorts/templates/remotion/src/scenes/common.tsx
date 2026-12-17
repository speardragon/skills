import React from 'react';
import {useCurrentFrame, useVideoConfig} from 'remotion';
import {cueTime} from '../captions';
import type {SlideData} from '../storyboard';

export const PANEL_W = 936;
export const PANEL_H = 440;

export type SceneProps = {slide: SlideData; accent: string};

/** cue 단어를 말하는 순간(프레임). cue 가 없으면 i/n 비율로 발화 구간에 분산 */
export const useCueFrames = (slide: SlideData, cues: Array<string | undefined>, spread: [number, number] = [0.08, 0.7]) => {
  const {fps} = useVideoConfig();
  const n = cues.length;
  return cues.map((cue, i) => {
    const ratio = n <= 1 ? spread[0] : spread[0] + ((spread[1] - spread[0]) * i) / (n - 1);
    // 말하기 직전 0.15초에 등장해야 자연스럽다
    return Math.max(6, Math.round((cueTime(slide, cue, ratio) - 0.15) * fps));
  });
};

export const useFrame = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return {frame, fps};
};

export const Center: React.FC<{children: React.ReactNode; style?: React.CSSProperties}> = ({children, style}) => (
  <div
    style={{
      position: 'absolute',
      inset: 0,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      ...style,
    }}
  >
    {children}
  </div>
);

/** 이모지는 OS 컬러 폰트로 렌더 — 크기만 지정 */
export const Emoji: React.FC<{char: string; size: number; style?: React.CSSProperties}> = ({char, size, style}) => (
  <span
    style={{
      fontSize: size,
      lineHeight: 1,
      fontFamily: "'Apple Color Emoji', 'Noto Color Emoji', sans-serif",
      display: 'inline-block',
      ...style,
    }}
  >
    {char}
  </span>
);
