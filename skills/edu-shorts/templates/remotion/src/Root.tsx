import React from 'react';
import {Composition} from 'remotion';
import {FPS, HEIGHT, TOTAL_FRAMES, WIDTH} from './storyboard';
import {ShortsVideo, type VideoProps} from './Video';

export const Root: React.FC = () => (
  <Composition
    id="EduShorts"
    component={ShortsVideo}
    durationInFrames={TOTAL_FRAMES}
    fps={FPS}
    width={WIDTH}
    height={HEIGHT}
    defaultProps={{guides: false} satisfies VideoProps}
  />
);
