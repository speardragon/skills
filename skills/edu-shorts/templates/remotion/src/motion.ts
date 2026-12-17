import type {CSSProperties} from 'react';
import {interpolate, spring} from 'remotion';

export const CLAMP = {
  extrapolateLeft: 'clamp',
  extrapolateRight: 'clamp',
} as const;

export const smooth = (frame: number, fps: number, delay = 0) =>
  spring({frame, fps, delay, config: {damping: 200}});

export const pop = (frame: number, fps: number, delay = 0) =>
  spring({frame, fps, delay, config: {damping: 11, stiffness: 170, mass: 0.6}});

// 임계 감쇠 이상 — 목표 위치를 지나치지 않고 착지(겹치면 안 되는 요소용)
export const settle = (frame: number, fps: number, delay = 0) =>
  spring({frame, fps, delay, config: {damping: 20, stiffness: 140, mass: 0.6}});

export const rise = (
  frame: number,
  fps: number,
  delay = 0,
  distance = 40,
): CSSProperties => {
  const p = spring({
    frame,
    fps,
    delay,
    config: {damping: 18, stiffness: 130, mass: 0.7},
  });
  return {
    opacity: interpolate(p, [0, 0.7], [0, 1], CLAMP),
    transform: `translateY(${(1 - p) * distance}px)`,
  };
};

export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

export const bob = (frame: number, seed: number, amp = 6) =>
  Math.sin((frame + seed * 17) / 11) * amp;
