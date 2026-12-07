// naver-vpn 설정 — ~/.config/naver-vpn/config.json (비밀값 없음. 비밀값은 Keychain service "naver-vpn")
// usage:
//   node vpn-config.mjs discover          온보딩용 현황(앱 프로필·마지막 아이디·Keychain·문자 DB)
//   node vpn-config.mjs write             stdin JSON을 검증해 저장(0600)
//   node vpn-config.mjs show              현재 설정
//   node vpn-config.mjs doctor            사용 전 점검. 실패 항목마다 fix 안내
//   node vpn-config.mjs passwords [별칭...] [--no-system]
//                                         설정된 프로필의 VPN 비밀번호 + Mac 암호를 한 입력창에서 받아 Keychain 저장
//                                         (붙여넣기·보기·"모든 VPN 같음" 지원, 비운 칸은 기존 값 유지)
// 다른 스크립트는 import { loadConfig, profile } 으로 쓴다.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, realpathSync, writeFileSync, chmodSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const SERVICE = 'naver-vpn';
export const APP = 'NAVER Cloud SSL VPN';
export const CONFIG_PATH = process.env.NAVER_VPN_CONFIG ?? join(homedir(), '.config/naver-vpn/config.json');
const APP_DATA = join(homedir(), 'Library/Application Support/ncurion-sa-client/vpn');
const SCRIPTS = dirname(fileURLToPath(import.meta.url));
const PORT = process.env.VPN_CDP_PORT ?? '9229';
export const DEFAULT_GMAIL_FROM = 'dl_sslvpn_otp@navercorp.com';

export class ConfigMissing extends Error {}

export function loadConfig() {
  if (!existsSync(CONFIG_PATH)) throw new ConfigMissing(`config not found: ${CONFIG_PATH} — run onboarding (SKILL.md "온보딩")`);
  const cfg = JSON.parse(readFileSync(CONFIG_PATH, 'utf8'));
  const errors = validate(cfg);
  if (errors.length) throw new Error(`invalid config ${CONFIG_PATH}: ${errors.join('; ')}`);
  return cfg;
}

export function profile(cfg, alias) {
  const p = cfg.profiles[alias];
  if (!p) throw new Error(`unknown profile "${alias}" (configured: ${Object.keys(cfg.profiles).join(', ')})`);
  return { alias, ...p, account: `vpn:${alias}` };
}

function validate(cfg) {
  const e = [];
  if (cfg?.version !== 1) e.push('version must be 1');
  const profiles = Object.entries(cfg?.profiles ?? {});
  if (!profiles.length) e.push('profiles is empty');
  for (const [alias, p] of profiles) {
    if (!/^[a-z0-9][a-z0-9_-]{0,31}$/.test(alias)) e.push(`profile alias "${alias}": use lowercase letters, digits, - or _`);
    if (!p?.name) e.push(`profile ${alias}: name required (app VPN name, e.g. aidt-prd)`);
    if (!p?.id) e.push(`profile ${alias}: id required`);
  }
  if (!['gmail', 'imessage', 'both'].includes(cfg?.otp?.source)) e.push('otp.source must be gmail | imessage | both');
  return e;
}

function appProfiles() {
  try {
    const alias = JSON.parse(readFileSync(join(APP_DATA, 'profiles/alias.json'), 'utf8'));
    return Object.entries(alias).map(([file, name]) => ({ file, name }));
  } catch { return []; }
}

// aidt-prd → prd. 겹치면 -vpn만 뗀 이름(aidt-dev, dbt-dev)
function suggestAliases(names) {
  const full = names.map((n) => n.toLowerCase().replace(/-vpn$/, ''));
  const short = full.map((s) => (s.match(/-(prd|prod|stg|stage|dev|qa|test)$/) || [])[1] ?? s);
  return short.map((a, i) => (short.indexOf(a) !== short.lastIndexOf(a) ? full[i] : a));
}

async function cdpStorage() {
  try {
    const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`, { signal: AbortSignal.timeout(1500) })).json();
    const page = list.find((t) => t.type === 'page');
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
    const v = await new Promise((r) => {
      ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id === 1) r(m.result?.result?.value); };
      ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate',
        params: { returnByValue: true, expression: '({ lastUsername: localStorage.lastUsername ?? null })' } }));
    });
    ws.close();
    return { port: true, ...v };
  } catch { return { port: false, lastUsername: null }; }
}

function keychainHas(service, account) {
  const args = ['find-generic-password', '-s', service];
  if (account) args.push('-a', account);
  return spawnSync('security', args, { stdio: 'ignore' }).status === 0;
}

// 이 스킬 이전 버전이 쓰던 항목 — 온보딩에서 새 이름으로 옮길지 묻는다
function legacyItems() {
  const found = [];
  for (const service of ['naver-ssl-vpn', 'macos-login']) {
    const r = spawnSync('security', ['find-generic-password', '-s', service], { encoding: 'utf8' });
    const acct = r.status === 0 ? (r.stdout.match(/"acct"<blob>="([^"]*)"/) || [])[1] : null;
    if (acct) found.push({ service, account: acct, kind: service === 'macos-login' ? 'system' : 'vpn' });
  }
  return found;
}

function helper(...args) {
  const r = spawnSync(join(SCRIPTS, 'helper.sh'), args, { encoding: 'utf8' });
  try { return JSON.parse(r.stdout); } catch { return { ok: false, error: r.stderr || r.stdout }; }
}

async function discover() {
  const configExists = existsSync(CONFIG_PATH);
  let current = null;
  try { current = configExists ? loadConfig() : null; } catch {}
  const profiles = appProfiles();
  const aliases = suggestAliases(profiles.map((p) => p.name));
  const storage = await cdpStorage();
  return {
    config: { path: CONFIG_PATH, exists: configExists, current },
    app: { installed: existsSync(`/Applications/${APP}.app`), debugPort: storage.port },
    lastUsername: storage.lastUsername,
    profiles: profiles.map((p, i) => ({ ...p, suggestedAlias: aliases[i], keychain: keychainHas(SERVICE, `vpn:${aliases[i]}`) })),
    keychain: { system: keychainHas(SERVICE, 'system'), legacy: legacyItems() },
    imessage: helper('otp-check'),
    user: process.env.USER,
  };
}

function readStdin() {
  try { return readFileSync(0, 'utf8'); } catch { return ''; }
}

function write() {
  const cfg = JSON.parse(readStdin());
  cfg.version ??= 1;
  if (cfg.otp && ['gmail', 'both'].includes(cfg.otp.source)) cfg.otp.gmail = { from: DEFAULT_GMAIL_FROM, ...cfg.otp.gmail };
  const errors = validate(cfg);
  if (errors.length) return { ok: false, errors };
  mkdirSync(dirname(CONFIG_PATH), { recursive: true });
  writeFileSync(CONFIG_PATH, JSON.stringify(cfg, null, 2) + '\n', { mode: 0o600 });
  chmodSync(CONFIG_PATH, 0o600);
  return { ok: true, path: CONFIG_PATH, config: cfg };
}

function passwords() {
  const cfg = loadConfig();
  const args = process.argv.slice(3);
  const wanted = args.filter((a) => !a.startsWith('--'));
  const aliases = wanted.length ? wanted : Object.keys(cfg.profiles);
  const fields = aliases.map((alias) => {
    const p = profile(cfg, alias);
    return { account: p.account, title: `${p.name} VPN 비밀번호`, hint: `별칭 ${alias} · 아이디 ${p.id}`, group: 'vpn' };
  });
  if (!args.includes('--no-system') && !wanted.length) {
    fields.push({ account: 'system', title: 'Mac 로그인 암호', hint: `${process.env.USER} — VPN 연결 때 뜨는 관리자 인증 창에 입력 · 저장할 때 검증`, group: 'system', verifySystem: true });
  }
  const r = spawnSync(join(SCRIPTS, 'helper.sh'), ['secret-form'], {
    input: JSON.stringify({ title: 'naver-vpn 비밀번호', fields }), encoding: 'utf8', stdio: ['pipe', 'pipe', 'ignore'],
  });
  try { return JSON.parse(r.stdout); } catch { return { ok: false, error: r.stdout || 'secret-form failed' }; }
}

async function doctor() {
  const checks = [];
  const add = (name, ok, detail, fix) => checks.push({ name, ok, ...(detail && { detail }), ...(!ok && fix && { fix }) });
  let cfg = null;
  try { cfg = loadConfig(); add('config', true, CONFIG_PATH); }
  catch (e) { add('config', false, String(e.message), 'SKILL.md "온보딩" 진행'); }

  add('app', existsSync(`/Applications/${APP}.app`), null, `${APP} 설치`);
  const names = new Set(appProfiles().map((p) => p.name));
  if (cfg) {
    for (const [alias, p] of Object.entries(cfg.profiles)) {
      add(`profile:${alias}`, names.has(p.name), `${p.name} / ${p.id}`, `앱에 "${p.name}" 프로필이 없음 — 앱에서 프로필을 받거나 설정 수정`);
      add(`keychain:vpn:${alias}`, keychainHas(SERVICE, `vpn:${alias}`), null,
        `node scripts/vpn-config.mjs passwords ${alias}`);
    }
  }
  add('keychain:system', keychainHas(SERVICE, 'system'), null,
    'node scripts/vpn-config.mjs passwords');
  add('swiftc', spawnSync('which', ['swiftc'], { stdio: 'ignore' }).status === 0, null, 'xcode-select --install');
  const se = spawnSync('osascript', ['-e', 'tell application "System Events" to get name of first process'], { stdio: 'ignore', timeout: 15000 });
  add('accessibility', se.status === 0, 'osascript → System Events', '시스템 설정 › 개인정보 보호 및 보안 › 손쉬운 사용(및 자동화)에서 이 터미널 앱 허용');
  const storage = await cdpStorage();
  add('debug-port', storage.port, `127.0.0.1:${PORT}`, 'scripts/launch-debug.sh (연결 중이면 사용자 허락 후 --force)');
  if (cfg && ['imessage', 'both'].includes(cfg.otp.source)) {
    const m = helper('otp-check');
    add('imessage:read', !!m.readable, m.error, '시스템 설정 › 개인정보 보호 및 보안 › 전체 디스크 접근 권한에서 이 터미널 앱 허용');
    if (m.readable) add('imessage:sms', m.messageCount > 0, `messages=${m.messageCount}`,
      'iPhone 설정 › 메시지 › 문자 메시지 전달에서 이 Mac 켜기(같은 Apple 계정으로 메시지 앱 로그인)');
  }
  return { ok: checks.every((c) => c.ok || c.name === 'debug-port'), checks };
}

// 심볼릭 링크(~/.claude/skills → 저장소)로 실행돼도 맞게 실제 경로로 비교
const isMain = process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url));
if (isMain) {
  const cmd = process.argv[2];
  const actions = { discover, write, doctor, passwords, show: () => loadConfig() };
  if (!actions[cmd]) { console.error('usage: discover | write (stdin JSON) | show | doctor | passwords [alias...] [--no-system]'); process.exit(64); }
  try {
    const result = await actions[cmd]();
    console.log(JSON.stringify(result, null, 1));
    if (result?.ok === false) process.exit(1);
  } catch (e) { console.error(String(e.message ?? e)); process.exit(e instanceof ConfigMissing ? 78 : 1); }
}
