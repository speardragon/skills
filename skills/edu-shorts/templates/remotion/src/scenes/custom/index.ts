import type React from 'react';
import type {SceneProps} from '../common';

// 기본 장면(hook/steps/compare/stat/checklist/code)으로 표현이 안 되는 주제 전용 SVG 장면을 여기에 등록한다.
// 예) export const CUSTOM_SCENES = {receptor: ReceptorScene};
//     script.json → "diagram": {"type": "custom", "name": "receptor", "props": {...}}
// 패널 크기 936x440(px). 레퍼런스: ~/dev/ray/ai-playground/shorts-samples/remotion-sample/src/diagram/
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const CUSTOM_SCENES: Record<string, React.FC<SceneProps & Record<string, any>>> = {};
