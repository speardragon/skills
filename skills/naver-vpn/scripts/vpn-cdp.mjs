// NAVER Cloud SSL VPN 앱을 Chrome DevTools Protocol로 조작한다. 마우스·포커스를 건드리지 않는다.
// 앱이 --remote-debugging-port=9229 로 떠 있어야 한다(launch-debug.sh).
// usage:
//   node vpn-cdp.mjs state                 화면 상태(JSON)
//   node vpn-cdp.mjs login <별칭>          (연결돼 있으면 해제 후) 프로필 선택 + 아이디 + 비밀번호 + 연결 → OTP 모달까지
//                                          별칭·VPN 이름·아이디는 ~/.config/naver-vpn/config.json
//   node vpn-cdp.mjs otp <6자리>           OTP 입력 후 모달의 연결 클릭
//   node vpn-cdp.mjs wait [초]             "연결됨" 또는 "연결종료"가 될 때까지 기다림(기본 60초)
//   node vpn-cdp.mjs disconnect            연결 해제 + 확인
//   node vpn-cdp.mjs demo                  클릭 없이 오버레이 커서만 화면 요소 위로 이동(with-overlay.sh 안에서)
// 비밀번호는 Keychain -> 이 프로세스 -> CDP websocket으로만 흐른다. stdout·argv에 나오지 않는다.
import { execFile, execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadConfig, profile as getProfile, SERVICE } from './vpn-config.mjs';

const PORT = process.env.VPN_CDP_PORT ?? '9229';
const OVERLAY_SH = join(dirname(fileURLToPath(import.meta.url)), 'overlay.sh');

// with-overlay.sh로 실행 중일 때만 클릭 대상을 오버레이에 보내고, 보이도록 잠깐 멈춘다
function overlayRunning() {
  try {
    const pid = Number(readFileSync(join(homedir(), 'Library/Caches/naver-vpn-overlay/pid'), 'utf8'));
    process.kill(pid, 0);
    return true;
  } catch { return false; }
}
const OVERLAY = overlayRunning();

async function evaluate(expression) {
  let list;
  try {
    list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  } catch {
    throw new Error(`debug port ${PORT} not reachable: run launch-debug.sh first`);
  }
  const page = list.find((t) => t.type === 'page');
  if (!page) throw new Error('VPN page target not found');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  const result = await new Promise((resolve) => {
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.id === 3) resolve(m);
      // 페이지의 mark()가 보낸 클릭 대상 좌표 → 오버레이 커서 이동
      if (m.method === 'Runtime.bindingCalled' && m.params?.name === '__vpnMark') {
        const { x, y, w, h, label } = JSON.parse(m.params.payload);
        execFile(OVERLAY_SH, ['focus', ...[x, y, w, h].map((n) => String(Math.round(n))), label ?? ''], () => {});
      }
    };
    if (OVERLAY) {
      ws.send(JSON.stringify({ id: 1, method: 'Runtime.enable' }));
      ws.send(JSON.stringify({ id: 2, method: 'Runtime.addBinding', params: { name: '__vpnMark' } }));
    }
    ws.send(JSON.stringify({ id: 3, method: 'Runtime.evaluate',
      params: { expression, returnByValue: true, awaitPromise: true } }));
  });
  ws.close();
  if (result.error || result.result?.exceptionDetails) {
    throw new Error(JSON.stringify(result.error ?? result.result.exceptionDetails.exception?.description));
  }
  return result.result.result.value;
}

// 페이지에 주입하는 도우미. 비밀번호 값은 절대 반환하지 않는다.
const PAGE_HELPERS = `
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const OVERLAY = ${OVERLAY};
  // 화면 좌표(좌상단 원점, pt) — 창 위치 + 제목 표시줄 높이 + 요소 위치
  const mark = async (el, label) => {
    // 창이 트레이로 숨겨져 있으면 건너뜀 — 가리킬 대상이 안 보이고, 숨은 페이지는 타이머가 느려져 대기가 수십 초로 늘어남
    if (!OVERLAY || !el || document.hidden || typeof window.__vpnMark !== 'function') return;
    const r = el.getBoundingClientRect();
    const top = window.screenY + (window.outerHeight - window.innerHeight);
    const left = window.screenX + (window.outerWidth - window.innerWidth) / 2;
    window.__vpnMark(JSON.stringify({ x: left + r.left, y: top + r.top, w: r.width, h: r.height, label }));
    await sleep(450);
  };
  const visible = (el) => !!el && el.offsetParent !== null;
  const setValue = (el, value) => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    setter.call(el, value);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  };
  const button = (text, root = document) => [...root.querySelectorAll('button')]
    .filter(visible).find((b) => b.innerText.trim() === text);
  const otpDialog = () => [...document.querySelectorAll('.v-dialog')]
    .find((d) => visible(d) && /OTP/.test(d.innerText));
  const waitFor = async (fn, ms) => { for (let t = 0; t < ms; t += 250) { const v = fn(); if (v) return v; await sleep(250); } return null; };
  const state = () => {
    const sel = document.querySelector('.v-select');
    const idInput = document.querySelector('input[placeholder="아이디를 입력해주세요"]');
    const text = document.body.innerText.replace(/\\s+/g, ' ');
    const status = (text.match(/연결 상태 (\\S+(?:\\([^)]*\\))?)/) || [])[1] ?? null;
    return {
      screen: location.hash,
      profile: visible(sel) ? sel.innerText.replace(/\\u200b/g, '').trim() : (text.match(/(aidt-\\w+) (연결|연결중|연결됨)/) || [])[1] ?? null,
      id: visible(idInput) ? idInput.value : null,
      status,
      otpVisible: !!otpDialog(),
      visible: !document.hidden,
      text: text.slice(0, 300),
    };
  };
`;

async function login(key) {
  const profile = getProfile(loadConfig(), key);
  let password;
  try {
    password = execFileSync('security', ['find-generic-password', '-s', SERVICE, '-a', profile.account, '-w'],
      { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).replace(/\n$/, '');
  } catch {
    throw new Error(`Keychain item missing: ${SERVICE} / ${profile.account} — scripts/helper.sh secret-prompt ${profile.account} "${profile.name} VPN 비밀번호"`);
  }
  return evaluate(`(async () => {
    ${PAGE_HELPERS}
    // 연결돼 있으면 해제부터(프로필 전환)
    const off = button('연결 해제');
    if (off) {
      await mark(off, '연결 해제'); off.click();
      const confirm = await waitFor(() => button('해제'), 3000);
      if (confirm) { await mark(confirm, '해제'); confirm.click(); }
      await waitFor(() => button('돌아가기'), 10000);
    }
    const back = button('돌아가기'); if (back) { await mark(back, '돌아가기'); back.click(); }
    const selEl = await waitFor(() => [...document.querySelectorAll('.v-select')].find((el) => el.__vue__), 5000);
    if (!selEl) return { ok: false, error: 'login screen not found', state: state() };
    const vm = selEl.__vue__;
    const item = vm.items.find((i) => i.text === ${JSON.stringify(profile.name)});
    if (!item) return { ok: false, error: 'profile item not found', state: state() };
    await mark(selEl, 'VPN 선택');
    vm.selectItem(item); await sleep(400);
    const idInput = document.querySelector('input[placeholder="아이디를 입력해주세요"]');
    await mark(idInput, '아이디');
    setValue(idInput, ${JSON.stringify(profile.id)});
    const pwInput = document.querySelector('input[type=password]');
    await mark(pwInput, '비밀번호');
    setValue(pwInput, ${JSON.stringify(password)});
    await sleep(300);
    const connect = button('연결');
    if (!connect) return { ok: false, error: 'connect button not found', state: state() };
    await mark(connect, '연결');
    connect.click();
    const dialog = await waitFor(otpDialog, 15000);
    return { ok: !!dialog, error: dialog ? undefined : 'otp dialog did not appear', state: state() };
  })()`);
}

async function otp(code) {
  if (!/^\d{6}$/.test(code ?? '')) throw new Error('OTP must be 6 digits');
  return evaluate(`(async () => {
    ${PAGE_HELPERS}
    const dialog = otpDialog();
    const input = dialog && [...dialog.querySelectorAll('input')].find(visible);
    if (!input) return { ok: false, error: 'otp input not found', state: state() };
    await mark(input, 'OTP');
    setValue(input, ${JSON.stringify(code)}); await sleep(300);
    const connect = button('연결', dialog);
    if (connect && !connect.disabled) { await mark(connect, '연결'); connect.click(); }
    await waitFor(() => !otpDialog(), 5000);
    return { ok: !otpDialog(), state: state() };
  })()`);
}

async function wait(seconds = 60) {
  const deadline = Date.now() + Number(seconds) * 1000;
  let s;
  while (Date.now() < deadline) {
    s = await evaluate(`(() => { ${PAGE_HELPERS} return state(); })()`);
    if (/^(연결됨|연결종료)/.test(s.status ?? '')) return { ok: s.status === '연결됨', state: s };
    await new Promise((r) => setTimeout(r, 2000));
  }
  return { ok: false, error: 'timeout', state: s };
}

async function disconnect() {
  return evaluate(`(async () => {
    ${PAGE_HELPERS}
    const b = button('연결 해제'); if (!b) return { ok: false, error: 'not connected', state: state() };
    await mark(b, '연결 해제'); b.click();
    const confirm = await waitFor(() => button('해제'), 3000);
    if (confirm) { await mark(confirm, '해제'); confirm.click(); }
    await waitFor(() => button('돌아가기'), 10000);
    return { ok: true, state: state() };
  })()`);
}

// 클릭 없이 보이는 버튼·입력란에 차례로 오버레이 커서만 옮긴다(좌표 확인용)
async function demo() {
  return evaluate(`(async () => {
    ${PAGE_HELPERS}
    const els = [...document.querySelectorAll('button, input:not([type=hidden]), .v-select')].filter(visible);
    for (const el of els) await mark(el, (el.innerText || el.placeholder || el.type || '').trim().slice(0, 12));
    return { ok: true, marked: els.length, overlay: OVERLAY };
  })()`);
}

const [cmd, arg] = process.argv.slice(2);
const actions = {
  state: () => evaluate(`(() => { ${PAGE_HELPERS} return state(); })()`),
  login: () => login(arg),
  otp: () => otp(arg),
  wait: () => wait(arg ?? 60),
  disconnect,
  demo,
};
if (!actions[cmd]) {
  console.error('usage: state | login <alias> | otp <code> | wait [sec] | disconnect | demo');
  process.exit(64);
}
try {
  const out = await actions[cmd]();
  console.log(JSON.stringify(out, null, 1));
  if (out && out.ok === false) process.exit(1);
} catch (e) {
  console.error(String(e.message ?? e));
  process.exit(1);
}
