---
name: delegate
description: 'ray-brain에서 pool 아이템을 다른 코딩 에이전트(claude/codex)에게 맡기고(hc run), 기록하고, 보고를 회수한다. 트리거: "위임해", "에이전트한테 맡겨", "이거 시켜", "위임 현황?", "에이전트들 뭐 하고 있어?", "delegate". hc(herdr-core)로 자식 터미널을 띄우는 일반 작업에도 쓴다.'
---

# delegate — hc로 에이전트에게 일 맡기기

메커니즘은 `hc`(herdr-core), 정책은 ray-brain 계약이다. `hc` 세부는 `hc --skill`이 원본이다 — 이 문서와 어긋나면 그쪽을 따른다.

## 0. 전제

- 위임은 **ray-brain 세션에서 발사**한다. 날짜는 `date +%F`.
- `$HC_TERMINAL_ID`가 내 주소다. 내가 `hc run`으로 띄운 터미널이 자식이고, 내가 끝나면 같이 끝난다(`--outlive-parent` 없을 때).
- `hc ls`에는 Ray의 다른 작업도 보인다. **내가 띄운 것만** 건드린다(`parent`가 내 주소인 것).

## 1. 발사 전 확인

1. **pool 아이템**을 정한다. 없으면 `_templates/item.md`로 만든다. 비어 있으면(목표·할 일 없음) 먼저 채운다(AGENTS §2.5-2).
2. **에이전트 종류와 모델은 매번 AskUserQuestion으로 묻는다.** 기본값을 두지 않는다. 선택지 예: claude(opus / sonnet / haiku), codex(모델은 `codex` 쪽 사용 가능 목록 기준). 작업 성격(조사·구현·리뷰)을 질문에 한 줄로 적어 판단을 돕는다.
3. **띄울 위치도 매번 같은 AskUserQuestion에서 묻는다** (2026-12-08 Ray 요청). 기본값을 두지 않는다. 전역 CLAUDE.md의 "herdr 패널/탭 vs 백그라운드 shell" 질문으로 대신하지 않는다. 대화형 일처럼 한쪽이 나아 보여도 추천 표시만 붙이고 반드시 묻는다.
   - `이 세션의 hc run --bg`: 이 세션의 자식 터미널로 띄우고 화면은 열지 않는다(§2 그대로). Ray는 필요하면 hc 주소로 들어간다.
   - `herdr 새 탭에 hc로`: `hc-cli` §1처럼 빈 셸 탭을 만든다.
     - 탭 만들기: `herdr-app do tab.new --name "[<용도>]" --space <내 space> --folder <repo> --focus false`
     - 응답의 터미널에 `hc label <t> item=pool/<파일>.md`
     - `hc send <t> "claude --model <모델> --permission-mode bypassPermissions \"<아이템 절대경로> 읽고 진행해줘 …\""`
     - 이 세션과 부모-자식 관계가 없다(내가 끝나도 살아 있음).
   - 어느 쪽이든 §3 기록(agent·model·terminal·session)은 똑같이 한다.
4. **읽기 전용 여부**도 필요하면 같이 묻는다. 읽기 전용이면 핸드오프에 "파일 수정·커밋·푸시·브랜치 변경 금지"를 적는다(별도 개념이나 이름은 두지 않는다).
5. 레포가 이미 다른 작업에 물려 있으면 worktree로 분리한다(`git worktree add`). 완료 후 원본 레포에서 `git worktree remove`.

## 2. 발사

```bash
hc run --bg --name <슬러그> --cwd <repo> \
  --label item=pool/<파일>.md \
  claude --model <모델> --permission-mode bypassPermissions \
  "<ray-brain 절대경로>/pool/<파일>.md 읽고 진행해줘

작업이 끝나면 마지막 메시지에 아래 블록을 넣어 주세요.
## ray-brain용 요약
- 결과: (1~3줄, 무엇이 어떻게 됐는지)
- 기억할 것: (나중에 찾을 사실 3~5개 — 설정값·경로·결정과 이유·누구와 얘기했는지)
- 남은 것: (있으면; 없으면 \"없음\")
- 산출물: (PR·커밋·문서·노션 링크)
비밀번호·토큰·연결 문자열은 적지 않습니다."
```

- **항상 `--bg`**. 없으면 자식 화면 전체가 내 출력으로 쏟아진다.
- **이름**: `[a-z][a-z0-9_-]{0,31}`, 살아 있는 터미널 중 유일. pool 슬러그(한글)를 못 쓰므로 아이템에서 딴 짧은 ascii(예: `rm-unauthorized-spec`).
- **첫 작업은 `run` 안에 넣는다.** 부팅 중인 에이전트에 따로 `send`하면 유실될 수 있다.
- **대화형으로만 띄운다.** `-p` 같은 일회성 모드 금지(지켜보고 다시 지시할 수 있어야 한다).
- 기본 권한은 `bypassPermissions`(codex면 `-s workspace-write -a on-request`). 더 약한 모드는 Ray가 요청할 때만.
- 핸드오프는 **아이템 절대경로 한 줄 + 완료 보고 블록**뿐이다. 명세를 프롬프트에 복사하지 않는다. `guide:`가 있으면 그 경로도 준다. **부모 식별 정보·콜백(`hc send $HC_TERMINAL_ID` 등)·"다른 에이전트가 시작함" 문구는 넣지 않는다.**
- 워커는 ray-brain 레포를 열거나 수정하지 않는다(경로도 알려주지 않는다 — 핸드오프의 pool 경로는 읽기용 명세 파일이다).
- 발사 결과에서 **`first_message.sent`가 false면 작업이 전달되지 않은 것**이다. 맹목적으로 재전송하지 말고 `hc read <t>`로 먼저 확인한다(신뢰 대화상자는 `hc keys <t> down enter`).

## 3. 기록 (발사 직후, 같은 턴)

pool 아이템 frontmatter에 `agent`(claude|codex) / `model` / `terminal`(hc 주소, 예 `t1s`) / `repo`를 적고, `## 로그`에 인계 한 줄을 추가한 뒤 커밋한다. 이 단계를 빼먹으면 위임이 pool에서 사라진다.

- `terminal` 값은 `hc run` 결과의 주소만 쓴다(추측 금지). 아이템과의 연결은 pool frontmatter(`terminal`)와 터미널 라벨(`item=`) 양쪽이 담당한다.

## 4. 회수

- 기다릴 땐 sleep·polling 금지. `hc wait <t>` 또는 `hc wait --children any|all`. `reason: timeout`은 실패가 아니라 중간 점검 — 다시 기다린다.
- 그동안 다른 일을 한다.
- 상태는 OSC 보고 값(`idle|working|done|blocked|error`)만 믿는다. 화면 글자로 짐작하지 않는다.
- `blocked`는 사람이 필요하다는 뜻이다. 화면을 읽고 Ray에게 묻는다. `--force`로 우회하지 않는다.
- 완료되면 `hc read <t> --lines 100`으로 **실제 결과를 읽고** `## ray-brain용 요약` 블록을 확인한다. 성공했으리라 추정하지 않는다.
- 요약이 없거나 불충분하면 `hc send <t> "요약 블록 형식으로 다시 정리해 주세요"`로 요청한다.

## 5. 완료 처리 (커맨더가 즉시)

1. 아이템 `## 로그`에 결과 반영, "기억할 것"은 knowledge로 증류, Jira 전환이 필요하면 처리.
2. **노션**: 아이템에 `notion`이 있으면 워커가 노션 페이지에 직접 기록하도록 핸드오프에 추가했어야 한다(상세 과정·결과는 워커가 쓰고, 완료 보고는 요약 3줄 + "노션 기록 완료" 여부). **커맨더는 노션에 쓰지 않는다** — 링크 보유와 내용 실재 확인(읽기)만.
3. 후속 조치가 없을 때만 done/archive.
4. **터미널 정리 전 AskUserQuestion**("터미널 <t> 정리할까요?") → Yes면 `hc kill <t>; hc rm <t>`. worktree를 썼으면 정리 여부도 함께 묻는다. 내가 띄운 터미널만 정리한다.

## 6. 관측 ("위임 현황?" / "에이전트들 뭐 하고 있어?")

`hc ls`(내 자식 + 라벨 `item=` 있는 터미널)와 `pool/*.md` 중 `terminal:`이 채워진 아이템을 교차 대조해 표로 보여준다.

| 아이템 | 터미널 | status | 마지막 로그 한 줄 |
|---|---|---|---|

- `hc ls`에는 있는데 pool에 없는 에이전트(Ray가 직접 띄운 것)는 **별도 줄로 표시만** 한다. 임의로 pool에 등록하지 않는다.
- 정기 루프: 아침 good-morning(라이트 훑기 — 상태 파악만) · 저녁 goodbye(딥다이브 — 화면·세션 로그를 읽고 아이템에 기록).

## 함정

1. 대기는 `hc wait`. sleep·polling 금지.
2. `--bg` 없이 에이전트를 띄우면 화면이 출력으로 쏟아진다.
3. `hc run`에 `--rm`을 주면 종료 시 터미널이 자동 삭제된다. 보고를 읽을 에이전트에는 쓰지 않는다(읽기 전에 사라진다).
4. 자식에게 다른 에이전트를 띄우게 하지 않는다(명시적으로 시킬 때만).
5. 이전 herdr 계열 명령(`herdr agent …`, `herdr pane …`)은 쓰지 않는다. 서버가 없다.
