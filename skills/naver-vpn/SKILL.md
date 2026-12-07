---
name: naver-vpn
description: NAVER Cloud SSL VPN 앱(macOS)을 제어한다 — 연결, 연결 해제, 프로필 전환, 상태 확인, 처음 쓸 때 온보딩(프로필·VPN별 비밀번호·Mac 암호·OTP 출처 설정). 앱 화면은 CDP(디버그 포트)로 마우스 없이 조작하고, OTP는 Gmail 또는 iMessage(문자)에서 읽고, 비밀번호는 Keychain에서 꺼내 넣으며 에이전트는 값을 보지 않는다. 조작 중에는 화면에 glow와 커서를 띄운다. "vpn 연결", "vpn 끊어", "vpn 상태", "vpn prd로 바꿔", "naver vpn", "vpn 설정", "vpn 비밀번호 바꿨어" 등을 요청할 때 사용.
---

# naver-vpn

NAVER Cloud SSL VPN 앱 하나에 대한 절차다. 기본은 **CDP 방식**(마우스·좌표 없음)이고, CDP가 안 될 때만 아래 "대체: 좌표 클릭 방식"을 쓴다. 기본 방식은 macOS 기본 도구(`osascript`, `security`, `swiftc`)만 쓴다. agent-desktop은 대체 방식의 좌표 클릭(`click-rel.sh`)에만 필요하다.

`S`는 이 SKILL.md가 있는 폴더의 `scripts/`다(보통 `S=~/.claude/skills/naver-vpn/scripts`).

## 절대 규칙 (비밀번호)

- 비밀번호 값을 읽거나 출력하는 명령을 쓰지 않는다. 금지: `security ... -w`를 직접 실행, 클립보드 읽기, 값을 명령 인자로 전달, CDP로 비밀번호란 `value` 읽기.
- **사용자에게 비밀번호를 채팅으로 묻지 않는다.** 받아야 하면 `vpn-config.mjs passwords`(macOS 입력창 → Keychain)를 쓴다. 사용자가 채팅에 비밀번호를 적으면 쓰지 말고, 입력창으로 다시 넣게 안내한다.
- VPN 비밀번호는 `vpn-cdp.mjs login`(대체 방식은 `paste-password.sh`)으로만, Mac 암호는 `admin-auth.sh`로만 넣는다.
- 입력 직후에는 스크린샷을 찍지 않는다. 결과는 `vpn-cdp.mjs state`/`wait`로 확인한다.

## 설정이 있는 곳

| 무엇 | 어디 |
|---|---|
| 프로필(별칭 → 앱의 VPN 이름, 아이디), OTP 출처 | `~/.config/naver-vpn/config.json` (비밀값 없음) |
| VPN 비밀번호 (프로필마다) | Keychain service `naver-vpn`, account `vpn:<별칭>` |
| Mac 로그인 암호 (관리자 인증 창용) | Keychain service `naver-vpn`, account `system` |

```json
{
  "version": 1,
  "profiles": {
    "prd": { "name": "aidt-prd", "id": "my_id_prd" },
    "stg": { "name": "aidt-stg", "id": "my_id_stg" }
  },
  "otp": {
    "source": "gmail",
    "gmail": { "from": "dl_sslvpn_otp@navercorp.com" },
    "imessage": { "sender": "+82…", "pattern": null }
  }
}
```

`otp.source`: `gmail` | `imessage` | `both`(문자를 먼저 기다려 보고 없으면 Gmail). `imessage.sender`가 없으면 아무 번호의 6자리 코드를 받는다. `pattern`은 첫 캡처 그룹이 코드인 정규식(기본: 6자리 숫자).

## 요청이 오면 먼저

1. `node $S/vpn-config.mjs doctor`.
2. `config`가 실패면(설정 없음) **온보딩**부터. 사용자에게 "처음 한 번만 설정하면 다음부터 바로 쓸 수 있다"고 알린다.
3. 다른 항목이 실패면 그 항목의 `fix`대로 고친다(Keychain 항목 없음 → `vpn-config.mjs passwords`, 권한 없음 → 사용자에게 설정 위치 안내). `debug-port` 실패는 연결 절차에서 `launch-debug.sh`가 처리하므로 무시한다.

## 온보딩

질문은 `AskUserQuestion`으로 묶어서 적게 한다. 비밀번호는 질문하지 않고 입력창으로 받는다.

1. **현황 파악**: `node $S/vpn-config.mjs discover`. 앱 설치 여부, 앱에 있는 VPN 목록(`profiles[].name`, 추천 별칭 `suggestedAlias`), 앱이 마지막으로 쓴 아이디(`lastUsername`, 디버그 포트가 열려 있을 때만), 기존 Keychain 항목(`keychain`), 문자 DB 상태(`imessage`)가 나온다. 앱이 없으면 설치를 안내하고 멈춘다.
2. **쓸 VPN 고르기**: `profiles`를 multiSelect로 보여 준다(라벨 `별칭 — VPN 이름`). 별칭은 추천값을 쓰되, 사용자가 다른 이름을 원하면 "Other"로 받는다.
3. **아이디**: VPN마다 묻는다. 선택지는 `lastUsername`(있으면), 이미 답한 다른 VPN 아이디에서 접미사만 바꾼 추측(`…_prd` → `…_stg`)이고, 나머지는 "Other"로 직접 입력받는다. 한 번의 `AskUserQuestion`에 질문 최대 4개까지 묶는다.
4. **OTP 출처**: `gmail` / `imessage`(문자) / `both`를 묻는다.
   - `imessage`·`both`: `$S/helper.sh otp-senders --days 30`으로 최근 6자리 코드를 보낸 번호를 찾아(`mentionsVPN: true` 우선) 보낸 번호로 제안한다. 코드는 출력되지 않는다. `imessage.readable: false`면 전체 디스크 접근 권한을, `messageCount: 0`이면 iPhone "문자 메시지 전달"을 먼저 안내한다. 번호를 모르면 비워 둔다(첫 연결 뒤 `otp-senders`로 채운다).
   - `gmail`: Gmail 커넥터(`search_threads`)를 쓸 수 있어야 한다. 보낸 사람은 기본값 `dl_sslvpn_otp@navercorp.com`.
5. **설정 저장**: `echo '<JSON>' | node $S/vpn-config.mjs write`. 응답의 `errors`가 있으면 고쳐서 다시.
6. **비밀번호 (한 창에서)**: `discover`의 `keychain.legacy`에 이전 항목이 있으면 먼저 "기존 값을 옮길까요?"라고 묻고, 그렇다면 해당 항목만 옮긴다(값은 파이프로만 흐른다):
   ```bash
   security find-generic-password -s <service> -a <account> -w | $S/helper.sh secret-store vpn:<별칭>   # kind: vpn
   security find-generic-password -s <service> -a <account> -w | $S/helper.sh secret-store system        # kind: system
   ```
   그다음 사용자에게 "곧 뜨는 창에 VPN별 비밀번호와 Mac 암호를 붙여넣어 달라(⌘V, 👁로 확인 가능, 모두 같으면 체크박스)"고 알리고:
   ```bash
   node $S/vpn-config.mjs passwords
   ```
   - 설정된 프로필마다 칸(VPN 이름·별칭·아이디 표시)과 Mac 로그인 암호 칸이 한 창에 뜬다. 이미 저장된 칸은 "✓ 저장됨"으로 표시되고, 비워 두면 기존 값을 유지한다.
   - "모든 VPN 비밀번호가 같음"을 체크하면 첫 칸 값을 모든 VPN에 저장한다.
   - Mac 암호는 저장 전에 검증하고, 틀리면 창을 닫지 않고 오류를 보여 준다.
   - 결과 `{"ok":true,"stored":[…],"kept":[…]}`. `cancelled`면 사용자가 취소한 것이니 다시 띄울지 묻는다.
7. **VPN 비밀번호 확인**: 입력창은 VPN 비밀번호가 맞는지 알 수 없다. 9단계 시험 연결의 로그인에서 "아이디 또는 비밀번호가 올바르지 않습니다"가 나오면 그 프로필만 `node $S/vpn-config.mjs passwords <별칭>`으로 다시 받는다.
8. **점검**: `node $S/vpn-config.mjs doctor`가 `ok: true`인지 확인한다.
9. **시험 연결**: "지금 한 번 연결해서 끝까지 확인할까요?"라고 묻고, 그렇다면 아래 "연결"을 진행한다.

### 설정 바꾸기

- "vpn 비밀번호 바꿨어" → `node $S/vpn-config.mjs passwords <별칭…>` (해당 프로필 칸만 뜬다).
- "Mac 암호 바꿨어" → `node $S/vpn-config.mjs passwords` (VPN 칸은 비워 두면 유지).
- VPN 추가·아이디 변경·OTP 출처 변경 → `vpn-config.mjs show`로 현재 값을 읽고 바꾼 JSON을 `write`. 새 프로필이면 6단계도.

## 연결 / 프로필 전환

```bash
$S/connect.sh <별칭>
```

- 진행 중에는 VPN 창을 앞으로 가져오고 화면에 glow를 띄운다(아래 "화면 표시"). 사용자에게 "끝날 때까지 키보드·마우스를 건드리지 말아 달라"고 한 줄 알린다.
- `exit 5`: 앱이 디버그 포트 없이 연결된 채 떠 있다. "디버그 포트를 붙이려면 앱을 재시작해야 해서 지금 연결이 끊긴다"고 알리고 허락받은 뒤 `$S/launch-debug.sh --force`, 다시 `connect.sh`.
- `exit 10` + `{"needOtp":true,"sinceUtc":…}`: Gmail에서 OTP를 찾는다(아래 "OTP — Gmail"). 찾으면 **바로**:
  ```bash
  $S/connect.sh --otp <6자리>
  ```
  OTP는 실제 터널 인증(관리자 암호 뒤)에서 다시 쓰이므로, 찾은 뒤 몇 분 넘기면 "연결종료(OTP가 올바르지 않습니다)"로 실패한다.
- `imessage` 출처면 `connect.sh <별칭>` 한 번으로 끝까지 진행한다.
- 마지막 줄이 `"step":"wait","ok":true,"status":"연결됨"`이면 `ping -c 3 172.16.0.1`로 확인하고 끝. `연결종료(OTP가 올바르지 않습니다)`면 처음부터 다시(새 OTP).

### OTP — Gmail

OTP 메일은 `otp.gmail.from`(기본 `dl_sslvpn_otp@navercorp.com`)에서 온다. 제목 "[네이버 클라우드 플랫폼] SSL VPN 접속을 위한 인증 OTP".

1. `search_threads` — `from:<보낸 사람> newer_than:1h`, `pageSize: 1`.
2. 최신 메시지 id로 `get_message`(`messageFormat: MINIMAL`). `date`(UTC)가 `sinceUtc` **이후**인지 확인한다. 이전 메일의 OTP를 쓰면 안 된다. 아직 없으면 10~15초 뒤 다시(보통 5~20초 안에 온다).
3. snippet의 `SSL VPN 인증 OTP 123456`에서 6자리를 꺼낸다.

## 연결 해제 · 상태

- 해제: `$S/with-overlay.sh node $S/vpn-cdp.mjs disconnect`
- 상태: `node $S/vpn-cdp.mjs state` (`profile`, `status`, `otpVisible`, `visible`). 디버그 포트가 없으면 `ping -c 3 172.16.0.1`과 `screencapture -x <path>`로 확인한다.

## 스크립트

| 스크립트 | 하는 일 |
|---|---|
| `vpn-config.mjs discover\|write\|show\|doctor` | 설정 파일 관리와 점검 |
| `vpn-config.mjs passwords [별칭…] [--no-system]` | 설정된 프로필의 VPN 비밀번호와 Mac 암호를 한 입력창에서 받아 Keychain 저장(붙여넣기·보기·모두 같음). 별칭을 주면 그 프로필 칸만 |
| `helper.sh secret-form` (stdin JSON) / `secret-prompt <account> <안내> [--verify-system]` | 입력창 도구 본체. 보통은 `passwords`를 쓴다 |
| `helper.sh secret-store <account>` | stdin 값을 Keychain에 저장(기존 항목 이전용) |
| `helper.sh secret-has <account>` | 항목 존재 여부 |
| `helper.sh otp-check \| otp-senders \| otp-latest --since <unix초> [--sender] [--wait] [--pattern]` | 메시지 DB(`~/Library/Messages/chat.db`)에서 문자 OTP 읽기 |
| `connect.sh <별칭> \| --otp <코드>` | 연결 전체 흐름 |
| `launch-debug.sh [--force]` | 디버그 포트로 앱을 띄운다. 포트 없이 연결된 채 떠 있으면 `exit 5` |
| `node vpn-cdp.mjs state\|login <별칭>\|otp <코드>\|wait [초]\|disconnect\|demo` | CDP로 앱 화면 조작. `demo`는 클릭 없이 오버레이 커서만 움직인다(좌표 확인용) |
| `admin-auth.sh` | 관리자 인증 창을 기다렸다가 앞으로 끌어와 Mac 암호 입력. 창이 안 뜨면 `prompt:false` |
| `with-overlay.sh <명령...>` | 명령 동안 VPN 창을 앞으로(`NAVER_VPN_SHOW=0`이면 생략) + glow·커서. 끝나면(실패·중단 포함) 끈다 |
| `show-app.sh` | VPN 창을 앞으로(최소화면 복원) |
| `overlay.sh start\|stop\|status\|focus\|focus-window\|blur\|mode` | 오버레이 직접 제어 |

Swift 도구(`helper.swift`, `overlay.swift`)는 처음 쓸 때 `~/Library/Caches/naver-vpn*/`에 빌드된다(`swiftc` 필요, 수 초).

## 화면 표시 (glow·커서)

앱을 조작하는 명령은 **항상 `with-overlay.sh`로 감싼다**(`connect.sh`는 이미 감싼다). 사용자가 "지금 건드리면 안 된다"는 걸 알 수 있게 하기 위해서다.

- 보라색 glow = 에이전트가 VPN 앱 조작 중. `vpn-cdp.mjs`가 클릭·입력 직전마다 대상 요소로 커서와 강조 테두리를 옮기고 0.45초 멈춘다.
- 주황색 glow = `admin-auth.sh`가 관리자 인증 창에 키보드로 암호를 넣는 중. 포커스를 실제로 가져가는 구간이다.
- VPN 창이 다른 창에 완전히 가려지면 페이지가 `document.hidden`이 되어 커서 이동을 생략한다(가려진 페이지는 타이머가 느려져 대기가 수십 초로 늘어나기 때문). `show-app.sh`가 시작할 때 창을 앞으로 가져온다.
- 표시 전용이다. 클릭은 통과되고, 스크린샷·화면 녹화에 찍히지 않는다.
- `with-overlay.sh`를 중첩하지 않는다. 안쪽이 끝날 때 바깥 오버레이까지 꺼진다.
- 셸이 죽으면 오버레이도 1초 안에 스스로 꺼진다(최대 15분). 남아 있으면 `overlay.sh stop`.

## 앱 구조 (검증됨)

- Electron 13(Vue + Vuetify) 앱. 화면 뒤에서 root 권한 `Contents/vpn/openvpn`을 띄운다. 이때 macOS 관리자 인증 창이 뜬다.
- `--remote-debugging-port=9229`로 띄우면 CDP로 화면 DOM을 직접 조작할 수 있다.
- 앱 데이터: `~/Library/Application Support/ncurion-sa-client/vpn/` (`profiles/*.ovpn`, `profiles/alias.json` = 파일 → VPN 이름, `vpn.log`). 마지막 아이디는 앱 `localStorage.lastUsername`.
- 창을 닫아도 앱은 종료되지 않는다(`close`를 막는다). 다시 띄우려면 프로세스를 종료해야 한다(`launch-debug.sh`가 처리). 단일 인스턴스라 한 번 더 실행하면 기존 창이 앞으로 나온다.
- 프로필을 바꿔도 앱이 아이디를 바꾸지 않으므로 `login`이 프로필별 아이디를 직접 넣는다.
- 서버 세션 설정(`vpn.log`의 PUSH_REPLY): `inactive 900 1` → 터널 트래픽이 15분 없으면 끊김.
- 게이트웨이는 `172.16.0.1`. 터널 인터페이스 `utunN` 번호는 연결마다 바뀐다.

## 알려진 실패

- 관리자 인증 창(SecurityAgent)이 **다른 모니터에 포커스 없이** 뜬다. `paste-admin-password.sh` 단독 호출은 `exit 4`(포커스 아님). `admin-auth.sh`는 frontmost로 올린 직후 입력하고 한 번 재시도한다.
- 인증 창에서 오래 기다리면 OTP가 만료돼 연결이 실패한다(약 4분 대기 후 실패 확인).
- `pgrep -f vpn/openvpn`은 osascript 명령줄도 잡는다. 터널 프로세스는 root 소유 `comm`으로 판별한다.
- System Events는 처음 깨어날 때 6~10초 걸린다. OTP 구간에서 불필요한 `osascript` 호출을 늘리지 않는다.
- 디버그 포트가 열려 있는 동안 이 Mac의 다른 로컬 프로세스도 `127.0.0.1:9229`로 앱을 조작할 수 있다.
- iMessage 경로는 iPhone "문자 메시지 전달"로 문자가 이 Mac 메시지 앱에 들어와야 동작한다. 터미널 앱에 전체 디스크 접근 권한이 필요하다.

## 대체: 좌표 클릭 방식 (CDP가 안 될 때만)

`agent-desktop` CLI와 스킬이 필요하다. 마우스 포인터를 가져가고 창이 앞으로 나온다. 쓰기 전에 사용자에게 알린다. 전체를 `with-overlay.sh bash -c '...'` 한 번으로 감싼다(좌표 클릭에는 오버레이 커서가 따라가지 않는다).

- 연결된 화면은 접근성 트리에 "연결 해제"와 확인 대화상자의 "해제" 버튼이 있어 ref로 클릭할 수 있다.
- 로그인 화면은 접근성 트리가 비어 있다(`ref_count: 0`). `scripts/click-rel.sh <x> <y>`로 창 상대 좌표(pt)를 클릭한다. 결과는 항상 스크린샷으로 확인한다. 스크린샷 픽셀 → pt는 `(픽셀 - 창 좌상단 픽셀) / 2`.

| 대상 | x, y | 상태 |
|---|---|---|
| 돌아가기 (연결 해제 후 화면) | 283, 580 | 검증됨 |
| VPN 선택 드롭다운 | 122, 211 | 미검증 |
| 아이디 입력란 | 180, 294 | 미검증 |
| 비밀번호 입력란 | 180, 373 | 검증됨 |
| 연결 버튼 | 180, 451 | 검증됨 |
| OTP 입력란 (모달) | 180, 300 | 미검증 |
| OTP 모달의 연결 버튼 | 284, 405 | 미검증 |

순서: 돌아가기 → (프로필·아이디 확인) → 비밀번호란 클릭 → `paste-password.sh <별칭>`(실패하면 다시 클릭하고 한 번 재시도) → 연결 → OTP 입력 → `admin-auth.sh` → 스크린샷 확인.

## 알려진 한계

- 관리자 인증 창은 키보드 입력이 필요해서 그 순간만 포커스를 가져간다(마우스는 움직이지 않는다).
- 관리자 암호는 클립보드 붙여넣기로 넣으므로 값이 클립보드에 잠깐 남는다. 끝나면 비우지만, 클립보드 기록 앱을 쓰면 남을 수 있다.
- Keychain 항목은 `security`가 만들어 `security`가 신뢰 앱으로 등록된다(읽을 때 승인 창 없음). 승인 창을 원하면 Keychain Access 앱에서 항목 접근 제어를 "접근 시 확인"으로 바꾼다. 그러면 연결할 때마다 승인해야 한다.
