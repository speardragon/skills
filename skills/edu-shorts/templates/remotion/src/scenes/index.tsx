import React from 'react';
import {COLORS} from '../theme';
import {ChecklistScene, CodeScene, CompareScene, HookScene, StatScene, StepsScene} from './builtin';
import {Center, Emoji, type SceneProps} from './common';
import {CUSTOM_SCENES} from './custom';

/** slide.diagram.type 에 맞는 장면. diagram 이 없으면 태그 아이콘만 있는 기본 장면 */
export const SceneFor: React.FC<SceneProps> = ({slide, accent}) => {
  const d = slide.diagram;
  if (!d) {
    return (
      <Center>
        <Emoji char="💡" size={140} />
      </Center>
    );
  }
  switch (d.type) {
    case 'hook':
      return <HookScene slide={slide} accent={accent} d={d} />;
    case 'steps':
      return <StepsScene slide={slide} accent={accent} d={d} />;
    case 'compare':
      return <CompareScene slide={slide} accent={accent} d={d} />;
    case 'stat':
      return <StatScene slide={slide} accent={accent} d={d} />;
    case 'checklist':
      return <ChecklistScene slide={slide} accent={accent} d={d} />;
    case 'code':
      return <CodeScene slide={slide} accent={accent} d={d} />;
    case 'custom': {
      const Custom = CUSTOM_SCENES[d.name];
      if (!Custom) {
        return (
          <Center style={{color: COLORS.bad, fontSize: 30, fontWeight: 700}}>
            custom 장면 '{d.name}' 이 src/scenes/custom/index.ts 에 없습니다
          </Center>
        );
      }
      return <Custom slide={slide} accent={accent} {...(d.props ?? {})} />;
    }
  }
};
