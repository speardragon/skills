import React from 'react';
import {AbsoluteFill, Html5Audio, Sequence, staticFile} from 'remotion';
import {Background, CaptionShell, Footer, Guides, ProgressBar, SlideCounter} from './Chrome';
import {Slide} from './Slide';
import {FULL_AUDIO, SLIDES} from './storyboard';
import {COLORS, FONT} from './theme';

export type VideoProps = {guides?: boolean};

export const ShortsVideo: React.FC<VideoProps> = ({guides = false}) => (
  <AbsoluteFill
    style={{
      backgroundColor: COLORS.bg,
      fontFamily: FONT,
      color: COLORS.text,
      wordBreak: 'keep-all',
    }}
  >
    <Background />
    <ProgressBar />
    <SlideCounter />
    <CaptionShell />
    <Footer />
    {SLIDES.map((slide) => (
      <Sequence key={slide.id} name={slide.id} from={slide.from} durationInFrames={slide.frames}>
        <Slide slide={slide} />
      </Sequence>
    ))}
    {/* 슬라이드별 mp3 대신 full.mp3 한 트랙 — storyboard의 start 값이 이 파일 기준 */}
    {FULL_AUDIO ? <Html5Audio src={staticFile(FULL_AUDIO)} /> : null}
    {guides ? <Guides /> : null}
  </AbsoluteFill>
);
