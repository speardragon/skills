---
name: edu-shorts
description: PPT 스타일 세로형(9:16, 1080×1920) 교육 쇼츠 영상을 만든다 — 주제를 받아 슬라이드 대본(script.json)을 쓰고, Typecast '필재' 보이스(없으면 edge-tts)로 내레이션을 만들고, 단어별 자막 싱크가 맞는 Remotion 영상으로 렌더해 검증까지 한다. "쇼츠 만들어줘", "교육 영상", "릴스용 설명 영상", "작업 내용을 영상으로", "30초 정리 영상", "TTS 넣은 슬라이드 영상"처럼 짧은 세로 설명 영상 제작이 언급되면 이 스킬을 쓸 것. 이미 만든 쇼츠의 대본·음성·디자인 수정에도 쓴다.
---

# 교육 쇼츠 만들기 (Typecast 필재 TTS + Remotion)

슬라이드 3~6장짜리 30~60초 세로 영상을 만든다. 모양은 템플릿이 정하고, 사람(에이전트)은 **대본과 다이어그램 선택**에 집중한다. 아래 절차를 순서대로 따르고, 마지막 `verify`가 통과하고 스틸을 눈으로 확인해야 끝난 것이다.

## 약속

- `SKILL_DIR` = 이 SKILL.md가 있는 폴더의 절대 경로. 명령의 `$SKILL_DIR`을 그 경로로 바꿔 실행한다.
- CLI는 하나: `python3 $SKILL_DIR/scripts/shorts.py <명령>` (표준 라이브러리 + ffmpeg/ffprobe + Node/npm, edge-tts 폴백만 uv 사용). 아래에서는 `shorts`로 줄여 쓴다.
- **최종 영상 라이브러리:** `~/dev/video/` (미디어 뷰어 규격: **1단계 폴더 = 카테고리 레일**, **2단계 폴더 = 시리즈/에피소드**, **파일명 = 영상 제목**).
  - 단편: `~/dev/video/<카테고리>/<제목>.mp4` (예: `~/dev/video/뇌과학/커피 마시면 잠이 깨는 진짜 이유.mp4`)
  - 시리즈: `~/dev/video/<카테고리>/<시리즈>/<제목>.mp4` (예: `~/dev/video/개발/도커 입문/01 레이어 캐시 원리.mp4`)
- **작업 프로젝트 폴더 `PROJ` 기본값:** `~/dev/ray/ai-playground/shorts-projects/YYYY-MM-DD-<slug>/` — Remotion 소스·오디오·스틸은 여기에 격리하고, `~/dev/video/`에는 완성된 `.mp4`만 저장한다(폴더 오염 방지).
- "이미지를 본다" = PNG 파일을 직접 열어 눈으로 확인. 파일 이름만 보고 넘어가지 않는다.
- 레퍼런스 원본(디자인 기준): `~/dev/ray/ai-playground/shorts-samples/remotion-sample` — 주제 전용 SVG 장면이 필요할 때 `src/diagram/`을 참고한다.

## 하지 않는 것

1. **API 키를 출력·커밋·하드코딩하지 않는다.** 키는 `TYPECAST_API_KEY` 환경변수 또는 `~/.config/typecast/env`(chmod 600)에만 있다. 스킬 폴더·프로젝트 폴더·채팅에 키를 쓰지 않는다.
2. 크레딧을 확인 없이 쓰지 않는다. Typecast 생성 전에는 항상 `--dry-run`으로 글자 수를 본다(무료 플랜 월 15,000자). 레이아웃 확인은 `--provider silent`로 한다.
3. 사실을 지어내지 않는다. 대본의 숫자·코드·결과는 출처(티켓, 커밋, 로그, 문서)에서 확인한 것만 쓴다. 코드 장면은 실제 diff에서 가져온다.
4. 안전영역(y 168~1330px) 밖에 핵심 텍스트·다이어그램을 두지 않는다.
5. 사용자가 요청하지 않았으면 영상을 외부(Slack, YouTube 등)에 올리지 않는다.

## 절차

### 0. 준비 확인 (처음 한 번)

```bash
which ffmpeg ffprobe node npm uv     # 없으면 brew install ffmpeg node uv
ls -l ~/.config/typecast/env         # -rw------- 이어야 함
python3 $SKILL_DIR/scripts/shorts.py voices --find 필재   # voice_id·지원 모델 확인 + ~/.config/typecast/voices-cache.json 캐시
```

키 파일이 없으면 만든다(값은 사용자가 직접 붙여넣는다):

```bash
mkdir -p ~/.config/typecast && chmod 700 ~/.config/typecast
printf 'TYPECAST_API_KEY="여기에_발급받은_키_붙여넣기"\n' > ~/.config/typecast/env && chmod 600 ~/.config/typecast/env
```

### 1. 프로젝트 만들기

먼저 `ls ~/dev/video 2>/dev/null`로 기존 카테고리(1단계 폴더)와 시리즈(2단계 폴더)를 확인해 기존 레일 이름과 일관되게 맞춘다.

```bash
shorts init --topic "영상 제목" --category "카테고리" --slug short-english-slug
# 시리즈 에피소드일 때:
shorts init --topic "01 에피소드 제목" --category "카테고리" --series "시리즈명" --slug short-english-slug
```

### 2. 대본 쓰기 → `PROJ/script.json`

형식과 다이어그램 종류는 `references/script-format.md`를 읽고 따른다. 핵심 규칙:

- 슬라이드 4~5장 기본(3~8장). 1장 = 훅(질문·문제), 가운데 = 원인/방법, 마지막 = 결론·체크리스트.
- `title`은 `\n`으로 나눈 **2줄**, 한 줄 약 10~11자. `highlight`는 제목 한 줄 안에 그대로 있는 단어.
- `narration`은 말하듯이, 슬라이드당 40~90자, 전체 200~450자(≈25~50초). 영어 약어는 읽는 대로 써도 된다(예: "스테이징").
- `diagram`은 슬라이드 내용에 맞는 종류 하나: `hook` · `steps` · `compare` · `stat` · `checklist` · `code` · `custom`.
- 다이어그램 요소마다 `cue`(내레이션 속 한 단어, 띄어쓰기 없이)를 달면 그 단어를 말하는 순간 등장한다.

```bash
shorts check <PROJ>        # 제목 넘침·highlight 위치·길이 검사. 통과해야 다음 단계
```

### 3. 무음 미리보기로 레이아웃 확인 (크레딧 0)

```bash
shorts tts <PROJ> --provider silent
shorts stills <PROJ> --guides --at 0.97     # out/stills/slide-NN.png + contact-sheet.png (빨간 선 = 안전영역)
```

`out/stills/contact-sheet.png`를 열어 본다: 한글 깨짐(□), 글자 넘침, 다이어그램 겹침, 안전영역 밖 내용. 문제가 있으면 script.json(문구·줄바꿈)이나 다이어그램 종류를 고치고 다시 본다.

### 4. 내레이션 생성 (Typecast 필재 → 없으면 edge-tts)

**음성을 만들기 전에 어떤 TTS를 쓸지 사용자에게 묻는다.** 사용자가 이미 정했으면 다시 묻지 않는다. `--provider auto`(기본값) 판단에 맡기지 않는다. 질문 도구가 있으면(Claude Code의 AskUserQuestion 등) 그걸 쓰고, 없으면 채팅으로 묻고 답을 기다린다.

- **Typecast 필재** — 품질 좋음, 크레딧 씀(무료 플랜 월 15,000자). `--dry-run`으로 이번 글자 수를 질문에 같이 보여 준다.
- **edge-tts** (`ko-KR-SunHiNeural`) — 무료, 키 필요 없음.

키가 없으면 Typecast 선택지 옆에 키 파일을 먼저 만들어야 한다고 알린다.

```bash
shorts tts <PROJ> --provider typecast --dry-run   # 이번에 쓸 글자 수(크레딧) 확인
shorts tts <PROJ> --provider typecast             # 기본: 필재 · 모델 자동(v31>v30>v21) · tempo 1.08 · normal
shorts tts <PROJ> --provider edge                 # 키가 없거나 무료 테스트: ko-KR-SunHiNeural
```

결과: `public/audio/slideN.mp3`(슬라이드별) → ffprobe로 길이 실측 → 슬라이드 사이 0.25초 무음 → `public/full.mp3` + `public/storyboard.json`(각 슬라이드 `start`·`duration`·`audioDuration`·`words`).

- 단어별 타임스탬프: Typecast는 `/v1/text-to-speech/with-timestamps?granularity=word`, edge-tts는 WordBoundary로 받아 자막 하이라이트와 다이어그램 cue에 쓴다. 없으면 글자 수 비례로 근사한다.
- **캐시:** 문장·보이스·옵션이 같은 슬라이드는 다시 만들지 않는다(크레딧 절약). 강제로 다시: `--force`.
- 옵션: `--voice <이름|voice_id>` `--model ssfm-v30` `--emotion normal|happy|toneup|tonedown|…|smart` `--intensity 1.0` `--tempo 1.08` `--gap 0.25`.
- 오류: 401 키 확인 · 402 크레딧 부족(→ edge) · 404 보이스(→ `shorts voices --refresh`) · 422 값 범위.

### 5. 실제 음성으로 스틸 확인

```bash
shorts stills <PROJ> --at 0.55     # 발화 중간 — 자막 하이라이트가 말하는 위치와 맞는지
```

contact-sheet를 열어 자막 진행·다이어그램 등장 시점이 맞는지 본다. 미세 조정은 `cue` 단어를 바꾸거나 `src/`를 고친다(필요하면 `npm run studio`로 미리보기).

### 6. 렌더 + 검증

```bash
shorts render <PROJ>     # PROJ/out/video.mp4 렌더 → 자동 verify → ~/dev/video/<카테고리>/[<시리즈>/]<제목>.mp4 저장
# 카테고리·시리즈·파일명만 바꿔서 저장할 때:
shorts render <PROJ> --category "개발" --series "Git 습관" --title "01 좋은 커밋 메시지"
```

verify가 확인하는 것: 1080×1920, 30fps, 오디오 스트림 있음, 재생시간 ≈ storyboard. 그리고 `out/frames/contact-sheet.png`(영상에서 직접 뽑은 프레임)를 **반드시 열어서** 한글·레이아웃을 눈으로 확인한다. ✗가 하나라도 있으면 끝난 게 아니다.

### 7. 보고

사용자에게: 라이브러리 영상 경로(`~/dev/video/<카테고리>/[<시리즈>/]<제목>.mp4`), 작업 폴더(`PROJ`), 길이, 보이스/모델, 쓴 크레딧(글자 수), 컨택트시트 이미지, 확인하지 못한 것.

## 디자인 고치기 (템플릿 구조)

| 파일 | 역할 |
|---|---|
| `src/theme.ts` | 색·폰트(Apple SD Gothic Neo)·안전영역 레이아웃 상수, 글자 폭 추정 `fitFont` |
| `src/Chrome.tsx` | 배경 그리드·글로우, 슬라이드 길이 비례 진행 바, `01 / 04` 카운터, 자막 카드·이퀄라이저, 푸터, 안전영역 가이드 |
| `src/Slide.tsx` | 태그 칩, 2줄 타이틀 + highlight 형광펜, 부제, 다이어그램 패널(936×440), 단어별 자막 |
| `src/scenes/builtin.tsx` | 기본 다이어그램 6종 |
| `src/scenes/custom/index.ts` | 주제 전용 SVG 장면 등록 (`diagram: {"type":"custom","name":"…"}`) |
| `src/captions.ts` | 타임스탬프 ↔ 띄어쓰기 단어 매칭, `cueTime` |
| `src/motion.ts` | `spring`/`interpolate` 프리셋(smooth·pop·settle·rise) |

규칙: 모든 모션은 `spring`/`interpolate`(CSS transition·animation 금지 — 렌더 프레임과 어긋남). 새 요소도 안전영역 안. 다이어그램 패널 크기(936×440)를 바꾸면 `scripts/shorts.py`의 레이아웃 상수도 같이 고친다.

## 다른 에이전트에서

Claude Code·Antigravity(AGY)·Codex 모두 같은 원본을 심볼릭 링크로 읽는다. 에이전트 전용 도구 없이 셸 명령만으로 끝까지 할 수 있다.

```
원본  /Users/goorm/dev/ray/skills/skills/edu-shorts
링크  ~/.claude/skills/edu-shorts · ~/.gemini/skills/edu-shorts · ~/.agents/skills/edu-shorts
```
