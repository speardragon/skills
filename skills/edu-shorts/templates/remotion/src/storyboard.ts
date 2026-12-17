import {interpolateColors} from 'remotion';
import raw from '../public/storyboard.json';
import type {Diagram} from './scenes/types';
import {PALETTE} from './theme';

export type Word = {text: string; start: number; end: number};

export type StoryboardSlide = {
  id: string;
  tag: string;
  title: string;
  highlight: string;
  subtitle: string;
  narration: string;
  accent?: string;
  diagram?: Diagram;
  audio: string;
  start: number;
  duration: number;
  audioDuration: number;
  /** 슬라이드 오디오 시작 기준 초 — 없으면 글자 수 비례로 근사 */
  words?: Word[];
};

export type Storyboard = {
  topic: string;
  footer?: string;
  width: number;
  height: number;
  fps: number;
  totalDuration: number;
  fullAudio: string;
  slides: StoryboardSlide[];
};

const data = raw as unknown as Storyboard;

export const FPS = data.fps;
export const WIDTH = data.width;
export const HEIGHT = data.height;
export const TOPIC = data.topic;
export const FOOTER = data.footer ?? data.topic;
export const FULL_AUDIO = data.fullAudio;
export const TOTAL_FRAMES = Math.max(1, Math.ceil(data.totalDuration * FPS));

export type SlideData = StoryboardSlide & {
  index: number;
  from: number;
  frames: number;
};

const starts = data.slides.map((s) => Math.round(s.start * FPS));

// 길이는 다음 시작 프레임과의 차 — duration을 각각 반올림하면 빈 프레임·겹침 발생
export const SLIDES: SlideData[] = data.slides.map((s, i) => ({
  ...s,
  index: i,
  from: starts[i],
  frames: (starts[i + 1] ?? TOTAL_FRAMES) - starts[i],
}));

export const slideAt = (frame: number): SlideData =>
  SLIDES.find((s) => frame < s.from + s.frames) ?? SLIDES[SLIDES.length - 1];

export const accentOf = (index: number) =>
  SLIDES[index]?.accent ?? PALETTE[index % PALETTE.length];

const ACCENT_BLEND_FRAMES = 12;
const accentInput = [0];
const accentOutput: string[] = [accentOf(0)];
SLIDES.slice(1).forEach((s, i) => {
  accentInput.push(s.from, s.from + ACCENT_BLEND_FRAMES);
  accentOutput.push(accentOf(i), accentOf(i + 1));
});

export const accentAt = (frame: number) =>
  accentInput.length < 2 ? accentOf(0) : interpolateColors(frame, accentInput, accentOutput);
