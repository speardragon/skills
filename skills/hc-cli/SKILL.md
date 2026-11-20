---
name: hc-cli
description: 'herdr 앱 창과 hc(herdr-core)로 터미널을 띄우고 읽고 기다리고 정리한다. 서버·dev 서버·watch처럼 사용자가 출력을 직접 봐야 하는 명령을 herdr 패널·새 탭에 띄울 때, 오래 걸리는 명령을 보이지 않는 hc 터미널로 돌릴 때, 터미널 출력 읽기·대기·종료 때 쓴다. 이전 `herdr pane/tab/agent …` CLI(herdr-cli)를 대체한다. 에이전트에게 일을 맡기는 건 delegate 스킬.'
---

# hc-cli — herdr 앱 + hc로 터미널 다루기

도구가 둘이고 역할이 다르다. 원본 매뉴얼은 `hc --skill`, `herdr-app --skill`이며 이 문서와 어긋나면 그쪽을 따른다.

| 도구 | 역할 | 기억법 |
|---|---|---|
| `hc` | 터미널(프로그램) 실행·읽기·대기·종료·메시지 | **실행과 관리** |
| `herdr-app` | 사용자 창에 보이는 space·tab·pane 배치 | **보이는 것** |

- 내 주소는 `$HC_TERMINAL_ID`(예: `t80`)다. pane id가 아니다.
- 터미널 주소는 `t7` 같은 id, 이름, `machine/t7` 중 아무거나 쓴다.
- 이전 `herdr pane|tab|agent …` 명령은 쓰지 않는다. 서버가 없다.

## 0. 전제 확인

- `$HC_TERMINAL_ID`가 비어 있으면 herdr 안이 아니다. 창을 조작하지 말고 호출자에게 알린다.
- 창 조작 전 `herdr-app status`가 성공하는지 본다(실행 중인 창이 있어야 한다).
- 베어 `herdr-app`(인자 없음)은 창을 열거나 올리므로 점검용으로 실행하지 않는다.
- 사용자의 앱·core를 중지·재시작·시그널하지 않는다(`hc server stop` 포함).

## 1. 사용자에게 보여줄 명령 띄우기 (서버·dev·watch)

사용자가 출력을 직접 볼 명령은 **빈 셸 패널(또는 탭)을 만들고 거기에 명령을 입력**한다. 셸이 남아 있어 프로그램이 죽어도 출력이 사라지지 않고, 사용자가 같은 터미널에서 이어서 칠 수 있다.

### 내 위치 찾기

`herdr-app do pane.split`·`tab.new`는 pane·space를 안 주면 **포커스된 곳**을 기준으로 한다. 포커스는 사용자가 보는 다른 패널일 수 있으므로 내 pane·space를 `ls`에서 찾아 명시한다.

```bash
read SPACE PANE < <(herdr-app ls | python3 -c '
import sys, json, os
me = os.environ["HC_TERMINAL_ID"]
for s in json.load(sys.stdin)["spaces"]:
    for t in s["tabs"]:
        for term in t["terminals"]:
            if term["terminal"] == me:
                print(s["id"], term["pane"]); sys.exit()
sys.exit(1)')
```

- 실패(exit 1)하면 나는 pane이 없는 sub-agent(`hc run`으로 띄워진 자식)다. 임의 pane에 붙이지 말고 호출자에게 알린다.

### 패널(분할)로 띄우기

```bash
RES=$(herdr-app do pane.split --direction right --pane "$PANE")   # 넓으면 right, 좁거나 세로로 길면 down
TERM_ID=$(printf '%s' "$RES" | python3 -c 'import sys,json; print(json.load(sys.stdin)["terminal"])')
hc send "$TERM_ID" "cd \"$PWD\" && npm run dev"
```

### 별도 새 탭으로 띄우기

```bash
RES=$(herdr-app do tab.new --name "dev" --space "$SPACE" --folder "$PWD" --focus false)
TERM_ID=$(printf '%s' "$RES" | python3 -c 'import sys,json; print(json.load(sys.stdin)["terminal"])')
hc send "$TERM_ID" "npm run dev"
```

- `--focus false`는 사용자 화면을 뺏지 않는다. 사용자가 방금 요청해서 바로 보길 원하면 생략한다.
- 탭 이름은 용도가 보이게 짓는다(`dev`, `api server`). 기본 번호 이름에 기대지 않는다.
- 응답은 `{ "pane", "terminal" }` 또는 `{ "space", "tab", "terminal" }` JSON이고, 실패하면 `{ "error": … }`에 exit 1이다. id는 응답에서 파싱하고 추측하지 않는다.

### 띄운 뒤

```bash
hc wait "$TERM_ID" --output "ready" --timeout 60   # 이 wait 시작 '이후' 출력만 매칭 — 이미 찍힌 줄은 못 잡는다
hc read "$TERM_ID" --lines 40                      # 기동 확인
```

- 갓 만든 셸에 `hc send`하면 셸 부팅이 끝나기 전에는 화면에 `^[[200~…^[[201~`(붙여넣기 이스케이프)가 찍힌 채 멈춰 보일 수 있다. 입력은 유실되지 않고 부팅이 끝나면 실행된다(2026-11-20 시험). 2~3초 뒤 `hc read`로 다시 확인하고, 그래도 비어 있을 때만 재전송한다(맹목적 재전송 금지 — 중복 실행된다).
- `hc wait`는 sleep·polling 대신 쓴다. `reason: timeout`은 실패가 아니라 중간 점검이다.
- 사용자에게 **터미널 주소(`t7`)와 탭·패널 위치**를 알린다. 이후 읽기·종료에 그 주소를 쓴다.

## 2. 보이지 않는 작업 터미널 (빌드·테스트·느린 명령)

화면 배치가 필요 없는 일은 `herdr-app` 없이 hc만 쓴다. 라벨 `herdr.space=`가 없는 터미널은 사용자 창에 안 보인다. 내 셸 도구가 명령 끝까지 막히지 않게, 느린 명령은 hc 터미널로 돌리고 `hc wait`로 기다린다.

```bash
hc run --bg --name tests cargo test
hc wait tests; hc read tests --lines 40; hc rm tests
hc run --bg --rm --no-notify --name build cargo build --release   # 종료코드만 필요하면 --rm
hc wait --children any                                             # 여러 개 중 먼저 끝나는 것
```

- `--rm`은 종료코드를 받은 뒤 터미널을 지운다. 출력을 읽어야 하면 쓰지 않는다.
- 사용자가 보게 하려고 일부러 `herdr.space` 라벨을 붙이지 않는다. 보여줄 땐 §1.
- `hc run`(`--bg` 없음)은 180초까지 막고, 넘기면 `[hc] still running as t3`와 exit 124를 낸다. 프로그램은 계속 돌므로 그 주소로 wait·read하고 중복 실행하지 않는다.

## 3. 읽기·상태·정리

```bash
hc ls                       # 살아 있는 터미널 전체(내 것만이 아니다)
hc get <t>                  # 한 터미널의 상태·현재 폴더
hc read <t> --lines 100     # 화면 + 히스토리
herdr-app ls                # space > tab > terminal 구조와 pane id
hc kill <t>; hc rm <t>      # 프로그램 종료 후 기록 제거
```

- 상태는 OSC 보고 값(`idle|working|done|blocked|error`)만 믿는다. 일반 프로그램(서버 등)은 상태가 없고 `hc wait`는 보통 종료까지 기다린다. 화면 글자로 짐작하지 않는다.
- `blocked`는 사람이 필요하다는 뜻이다. 화면을 읽고 사용자에게 묻는다. `send --force`로 권한 결정을 우회하지 않는다.
- **내가 만든 터미널·패널·탭만 정리한다.** 사용자가 띄운 것은 요청 없이 닫지 않는다. 서버를 사용자에게 보여주려고 띄웠다면 정리 전에 먼저 묻는다.
- 패널을 닫을 땐 `herdr-app do pane.close --pane <id>`, 탭은 `herdr-app do tab.close --id <id> --confirmed true`(셸의 프로그램도 함께 끝나고 `hc ls`에서 사라진다). 창은 두고 프로그램만 끝낼 땐 `hc kill`.

## 4. 명령 형식·기타

- `herdr-app do <command> --key value`(배열·객체는 JSON) 또는 `herdr-app do <command> '<JSON>'`. 인자 이름은 `herdr-app commands`로 확인한다. 모르는 인자는 에러가 난다.
- 대상 id(`id`, `pane`, `space`, `terminal`)는 문자열이다. 다이얼로그가 뜨지 않으므로 필수 인자를 모두 준다.
- 에이전트를 새 탭에서 띄우려면 `herdr-app do tab.new --name <이름> --argv '["claude"]' --task "<첫 메시지>"`. 위임·기록·회수까지 필요하면 `delegate` 스킬.
- 다른 머신은 `--on <machine>`(`hc run --on vps …`, `hc exec --on vps …`). 원격 파일은 `hc file read|write|edit --on`.
- 창 상태는 `herdr-app status`, 화면 캡처는 `herdr-app shot <file.png>`.

## 함정

1. `herdr pane|tab|agent …` 명령을 쓰지 않는다.
2. 에이전트를 `hc run --bg` 없이 띄우지 않는다(자식 화면이 내 출력으로 쏟아진다).
3. 포커스 기준 기본값에 기대지 않는다. `--pane`·`--space`를 명시한다.
4. `$HC_TERMINAL_ID`를 pane id 자리에 쓰지 않는다. 터미널 주소와 pane id는 다르다.
5. 사용자가 보게 할 명령을 `hc run --bg`만으로 띄우면 창에 안 보인다.
6. `hc wait --output X`는 wait 시작 이후 출력만 본다. 먼저 `hc read`로 이미 떴는지 확인한다.
