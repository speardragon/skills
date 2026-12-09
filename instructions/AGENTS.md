Always write Korean (and other non-ASCII) strings in tool-call parameters as literal UTF-8; never as \uXXXX unicode escapes.

For web research, page retrieval, and reading website content, use the built-in web-fetch and web-search tools by default without asking the user to choose a browser tool. Only when a task requires direct browser interaction (such as clicking, typing, filling forms, navigating an interactive UI, or taking browser screenshots), ask the user (via AskUserQuestion or the available user-question tool) which browser tool to use before proceeding — options: `agent-browser`, `aside-browser`, `google chrome devtools mcp`.

When running any `gh` command, first check whether `GH_TOKEN` is already set in the shell environment. If it is, leave it alone and just run the command as-is. If it is NOT set, multiple gh accounts are logged in on this machine and the active one drifts, so ask the user (via AskUserQuestion) which account to use — `ray-goorm` or `speardragon` — before running the command, then prefix the command with `GH_TOKEN="$(gh auth token --hostname github.com --user <chosen-account>)"`, e.g. `GH_TOKEN="$(gh auth token --hostname github.com --user speardragon)" gh repo fork hmu332233/mission-control-labels`.

Bash 도구를 호출할 때는 항상 `description`을 채우고, 한국어로 이 명령이 무엇을 하는지 핵심만 평문으로 쓴다(5~10단어). 명령어·플래그·경로를 그대로 옮기지 않는다. Agent 도구의 `description`도 한국어로 쓴다. `description`은 사용자 화면에 그대로 표시되므로 토큰·비밀번호·내부 경로 같은 민감한 값은 넣지 않는다.

백그라운드로 명령을 실행해야 할 때(Bash `run_in_background`, 즉 상태줄에 shell로 뜨는 것)는 어떻게 띄울지 스스로 판단하지 말고, 실행 전에 항상 AskUserQuestion으로 사용자에게 먼저 묻는다. 사용자가 출력을 직접 보고 싶을 수 있기 때문이다.
- 질문 1 — 실행 방식: `herdr 패널/탭에 띄우기` · `백그라운드 shell`. 명령 성격에 따라 추천 옵션을 첫 번째에 두고 "(Recommended)"를 붙인다: 서버·dev 서버·watch처럼 계속 떠 있어야 하는 명령(`npm run start`, `npm run dev` 등)은 herdr, 그 외(빌드·테스트·일회성 작업 등)는 백그라운드 shell.
- 질문 2 — herdr 배치(질문 1과 같은 호출에 함께 묻는다): `현재 탭에 패널 분할` · `별도 새 탭`.
- herdr 선택 시: `hc-cli` 스킬 §1 절차로 실행(빈 셸 패널·탭을 `herdr-app do`로 만든 뒤 `hc send`로 명령 입력). 이전 `herdr pane|tab …` 명령은 쓰지 않는다. 실행 후 터미널 주소(`t7`)와 위치를 사용자에게 알리고, `hc wait --output`·`hc read`로 기동 확인.
- `$HC_TERMINAL_ID`가 비어 있거나 `herdr-app status`가 실패하면 herdr 선택지를 빼고 백그라운드 shell로 진행(질문 생략).
- 사용자가 요청에서 방식을 이미 지정했으면(예: "herdr 새 탭에 띄워줘") 다시 묻지 않고 그대로 따른다.

HTML 파일을 만들어 달라는 요청(리포트·정리 문서·시각화·프로토타입·데모 등 단독 HTML 산출물)은 모두 `~/dev/html/<카테고리>/` 아래에 만든다. 작업 디렉터리·scratchpad·프로젝트 폴더에 두지 않는다.
- 카테고리는 먼저 `ls ~/dev/html`로 기존 폴더를 보고 맞는 것을 재사용한다. 맞는 게 없을 때만 짧은 소문자 kebab-case 이름으로 새로 만든다(예: `aidt`, `reports`, `reading`, `prototypes`, `diagrams`, `personal`). 필요하면 한 단계 하위 폴더까지 쓴다(예: `aidt/csap`).
- 파일명은 내용을 알 수 있는 kebab-case에, 날짜가 의미 있으면 `YYYY-MM-DD-` 접두사를 붙인다.
- 만든 뒤 전체 절대 경로를 알려 준다.
- 예외: 프로젝트 코드의 일부인 HTML(앱 템플릿·정적 페이지·테스트 픽스처 등)은 그 프로젝트 안에 둔다.
