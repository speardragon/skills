# script.json 형식

`shorts tts`가 이 파일을 읽어 `public/storyboard.json`(타이밍·타임스탬프 포함)을 만든다. **사람이 고치는 파일은 script.json 하나**이고 storyboard.json은 직접 고치지 않는다.

```jsonc
{
  "topic": "커피 마시면 잠이 깨는 진짜 이유",   // 영상 제목 → 기본 MP4 파일명(<topic>.mp4)
  "category": "뇌과학",                         // 1단계 폴더 = 카테고리 레일 (~/dev/video/<category>/, 기본 '일반')
  "series": "",                                // (선택) 2단계 폴더 = 시리즈명 (있으면 ~/dev/video/<category>/<series>/)
  "filename": "",                              // (선택) 파일명 직접 지정(.mp4 제외). 비우면 topic 사용
  "footer": "뇌과학 30초 정리",                 // 안전영역 아래 작은 문구(가려져도 되는 정보). 없으면 topic
  "slides": [
    {
      "tag": "STEP 01",                         // 상단 칩. 짧게(2~12자)
      "title": "깨어 있을수록 뇌에\n아데노신이 쌓입니다",  // 2줄, \n 하나. 줄당 ~11자(넘치면 글자 크기 자동 축소, 한계 넘으면 check 실패)
      "highlight": "아데노신",                   // 제목 한 줄 안에 그대로 있는 단어 → 강조색 + 형광펜
      "subtitle": "수용체에 붙으면 '피곤해!' 신호 발동",  // 한 줄 보조 설명(~24자)
      "narration": "우리가 깨어 있을수록 …",       // TTS로 읽을 문장. 40~90자
      "accent": "#FB923C",                      // (선택) 슬라이드 강조색. 없으면 팔레트 순환
      "diagram": { "type": "steps", "items": [ … ] }   // (선택) 아래 종류 중 하나. 없으면 💡
    }
  ]
}
```

## 대본 쓰는 법

- **훅 → 설명 → 결론** 순서. 첫 슬라이드는 질문이나 의외의 사실로 시작한다.
- 제목은 "핵심 주장", 부제는 "한 줄 근거", 내레이션은 "말로 풀어쓴 설명". 셋이 같은 말을 반복하지 않게 한다.
- 내레이션은 구어체 존댓말, 한 문장 25자 안팎. 숫자·약어는 읽히는 대로(예: "stg" → "스테이징").
- 자막 카드는 3줄까지 들어간다. 길면 슬라이드를 나눈다.

## 다이어그램 종류 (패널 936×440)

모든 항목의 `cue`는 **내레이션 속 한 단어의 일부(띄어쓰기 없이)**. 그 단어가 처음 발화될 때 등장한다. 없으면 발화 구간에 고르게 나눠 등장.

| type | 언제 | 필드 |
|---|---|---|
| `hook` | 첫 슬라이드, 문제 제기 | `emoji`(1개), `keywords`(2~4개, 문자열 또는 `{text,cue}`), `badge`("?","!") |
| `steps` | 순서·원인 사슬·흐름 | `items`: 2~4개 `{label, icon?, note?, cue?}` |
| `compare` | 전/후, 나쁜 예/좋은 예 | `left`/`right`: `{label, items[], tone: bad\|good\|neutral, cue?}` |
| `stat` | 숫자 하나가 핵심 | `value`, `from?`, `prefix?`, `suffix?`, `decimals?`, `label`, `bars?`(`{label,value,highlight?}` 2~4개), `cue?` |
| `checklist` | 결론·확인 항목 | `items`: 2~5개 `{text, done?(false면 ✕), cue?}` |
| `code` | 코드 변경 설명 | `lines`(최대 10줄), `file?`, `highlight?`(줄 번호), `diff?`(true면 `-`/`+`/` ` 접두어로 전→후 표시), `cue?` |
| `custom` | 위로 표현 안 되는 주제 전용 그림 | `name`(src/scenes/custom 등록 키), `props?` |

### 예시

```json
{"type": "hook", "emoji": "☕", "keywords": [{"text": "카페인", "cue": "커피"}, "에너지?"], "badge": "?"}
{"type": "steps", "items": [{"icon": "🧠", "label": "아데노신 쌓임", "cue": "쌓여"}, {"icon": "🔒", "label": "수용체 결합"}, {"icon": "😪", "label": "피곤 신호", "note": "졸음"}]}
{"type": "compare", "left": {"label": "커피 전", "tone": "bad", "items": ["피로 신호 ON"]}, "right": {"label": "커피 후", "tone": "good", "items": ["신호 차단"], "cue": "막아"}}
{"type": "stat", "value": 5, "suffix": "시간", "label": "카페인 반감기", "cue": "반감기"}
{"type": "checklist", "items": [{"text": "오후 2시 이후 금지", "cue": "오후"}, {"text": "하루 400mg 이하"}]}
{"type": "code", "file": "classroom.js", "diff": true, "cue": "빈", "lines": ["-throw new NotFoundError('…');", "+return [];"]}
```

## 커스텀 장면 만들기

1. `src/scenes/custom/MyScene.tsx` 작성 — `SceneProps`(`slide`, `accent`)를 받고, 프레임은 `useCurrentFrame()`(슬라이드 시작 기준), 시점은 `useCueFrames(slide, ['단어'])`로 맞춘다. SVG `viewBox="0 0 936 440"`.
2. `src/scenes/custom/index.ts`의 `CUSTOM_SCENES`에 등록.
3. script.json: `"diagram": {"type": "custom", "name": "my-scene", "props": {…}}`.
4. 참고: `~/dev/ray/ai-playground/shorts-samples/remotion-sample/src/diagram/`(수용체·분자 장면).
