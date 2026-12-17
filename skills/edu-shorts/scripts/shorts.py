#!/usr/bin/env python3
"""edu-shorts CLI — 9:16 교육 쇼츠(Remotion) 제작 도구.

표준 라이브러리 + ffmpeg/ffprobe + (선택) uv 만으로 동작한다.

  shorts.py init    [dir] [--topic T] [--category C] [--series S] [--no-install]  새 프로젝트
  shorts.py check   <dir>                              script.json 문법·레이아웃 검사
  shorts.py voices  [--refresh] [--find 필재]           Typecast 보이스 조회·캐시
  shorts.py tts     <dir> [--provider typecast|edge] [--dry-run] [--force] ...
  shorts.py stills  <dir> [--guides]                   슬라이드별 스틸 PNG + 컨택트시트
  shorts.py render  <dir> [--category C] [--series S] [--title T] [--no-publish]  MP4 렌더 + verify + ~/dev/video 저장
  shorts.py verify  <dir>                              ffprobe 검사 + 프레임 추출

API 키: 환경변수 TYPECAST_API_KEY → 없으면 ~/.config/typecast/env 를 읽는다.
키 값은 어떤 출력에도 찍지 않는다.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_DIR / "templates" / "remotion"
CONFIG_DIR = Path.home() / ".config" / "typecast"
ENV_FILE = CONFIG_DIR / "env"
VOICE_CACHE = CONFIG_DIR / "voices-cache.json"
API = "https://api.typecast.ai"

VIDEO_LIBRARY_DIR = Path.home() / "dev" / "video"
PROJECTS_DIR = Path.home() / "dev" / "ray" / "ai-playground" / "shorts-projects"
DEFAULT_CATEGORY = "일반"

DEFAULT_VOICE_NAME = "필재"
EDGE_VOICE = "ko-KR-SunHiNeural"
MODEL_PREFERENCE = ["ssfm-v31", "ssfm-v30", "ssfm-v21"]
COMPOSITION_ID = "EduShorts"

# 레이아웃 한계(템플릿 theme.ts와 같은 값, 1080x1920 기준 px)
CONTENT_W = 936
TITLE_FONT = 82
TITLE_MIN_FONT = 64
SUBTITLE_FONT = 38
SUBTITLE_W = CONTENT_W - 24
SCENE_TYPES = {"hook", "steps", "compare", "stat", "checklist", "code", "custom"}


# ───────────────────────── 공통 ─────────────────────────

def die(msg: str, code: int = 1) -> None:
    print(f"✖ {msg}", file=sys.stderr)
    sys.exit(code)


def info(msg: str) -> None:
    print(f"▸ {msg}")


def warn(msg: str) -> None:
    print(f"! {msg}")


def need(tool: str) -> None:
    if not shutil.which(tool):
        die(f"{tool} 이(가) 필요합니다. (brew install {'ffmpeg' if tool.startswith('ff') else tool})")


def load_api_key() -> str | None:
    key = os.environ.get("TYPECAST_API_KEY", "").strip()
    if key:
        return key
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:]
            name, _, value = line.partition("=")
            if name.strip() == "TYPECAST_API_KEY":
                value = value.strip().strip('"').strip("'")
                if value and not value.startswith("여기에"):
                    return value
    return None


def http(method: str, path: str, key: str, body: dict | None = None, query: str = "") -> tuple[int, bytes, str]:
    url = f"{API}{path}{'?' + query if query else ''}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("X-API-KEY", key)
    req.add_header("User-Agent", "edu-shorts/1.0")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                return res.status, res.read(), res.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            payload = e.read()
            if e.code in (429, 500, 502, 503) and attempt < 3:
                wait = 2 ** attempt * 2
                warn(f"Typecast {e.code} — {wait}s 후 재시도")
                time.sleep(wait)
                continue
            return e.code, payload, e.headers.get("Content-Type", "")
        except urllib.error.URLError as e:
            if attempt < 3:
                time.sleep(2)
                continue
            die(f"Typecast 연결 실패: {e.reason}")
    die("Typecast 재시도 한도 초과")
    raise AssertionError


def explain_http_error(code: int, payload: bytes) -> str:
    hint = {
        400: "요청 형식 오류",
        401: "API 키가 틀렸거나 만료됨 (~/.config/typecast/env 확인)",
        402: "크레딧 부족 — 무료 플랜 월 15,000자. --provider edge 로 테스트 가능",
        404: "voice_id 또는 경로를 찾을 수 없음 (shorts.py voices --refresh)",
        422: "파라미터 값 오류(모델·감정·속도 범위 확인)",
        429: "요청이 너무 많음 — 잠시 후 다시",
    }.get(code, "알 수 없는 오류")
    text = payload[:400].decode("utf-8", "replace")
    return f"Typecast HTTP {code}: {hint}\n  응답: {text}"


def ffprobe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        die(f"파일이 없습니다: {path}")
    except json.JSONDecodeError as e:
        die(f"JSON 문법 오류 {path}:{e.lineno}:{e.colno} {e.msg}")
    raise AssertionError


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def project_dir(arg: str) -> Path:
    p = Path(arg).expanduser().resolve()
    if not (p / "package.json").exists():
        die(f"Remotion 프로젝트가 아닙니다(package.json 없음): {p}\n  먼저: shorts.py init {arg}")
    return p


# ───────────────────────── 레이아웃 추정 ─────────────────────────

def text_width_em(text: str) -> float:
    """Apple SD Gothic Neo 기준 대략 폭(em). 한글 0.92, 영문·숫자 0.56, 공백 0.28."""
    w = 0.0
    for ch in text:
        if ch == " ":
            w += 0.28
        elif ord(ch) >= 0x1100:
            w += 0.92
        elif ch in "il.,:;'!|":
            w += 0.3
        elif ch.isupper() or ch in "mwMW@%&":
            w += 0.68
        else:
            w += 0.56
    return w


def check_script(script: dict) -> list[str]:
    problems: list[str] = []
    slides = script.get("slides")
    if not isinstance(slides, list) or not slides:
        return ["slides 배열이 비었습니다"]
    if not 3 <= len(slides) <= 8:
        problems.append(f"슬라이드 {len(slides)}장 — 쇼츠는 3~8장 권장(기본 4~6)")
    total_chars = 0
    for i, s in enumerate(slides, 1):
        tag = f"slide{i}"
        for field in ("tag", "title", "highlight", "subtitle", "narration"):
            if not str(s.get(field, "")).strip():
                problems.append(f"{tag}: '{field}' 비어 있음")
        title = str(s.get("title", ""))
        lines = title.split("\n")
        if len(lines) > 2:
            problems.append(f"{tag}: 제목은 2줄까지('\\n' 1개) — 지금 {len(lines)}줄")
        for line in lines:
            need_px = text_width_em(line) * TITLE_MIN_FONT
            if need_px > CONTENT_W:
                problems.append(f"{tag}: 제목 줄 '{line}' 이 너무 김(최소 글자 크기로도 {need_px:.0f}px > {CONTENT_W}px) — 줄을 나누거나 줄이기")
        hl = str(s.get("highlight", ""))
        if hl and not any(hl in line for line in lines):
            problems.append(f"{tag}: highlight '{hl}' 가 제목 한 줄 안에 그대로 있어야 함")
        sub = str(s.get("subtitle", ""))
        if text_width_em(sub) * SUBTITLE_FONT > SUBTITLE_W:
            problems.append(f"{tag}: subtitle 이 한 줄을 넘음(약 {text_width_em(sub) * SUBTITLE_FONT:.0f}px > {SUBTITLE_W}px)")
        narration = str(s.get("narration", ""))
        total_chars += len(narration)
        if len(narration) > 2000:
            problems.append(f"{tag}: narration 2000자 초과(Typecast 한도)")
        if len(narration) > 120:
            problems.append(f"{tag}: narration {len(narration)}자 — 자막 카드가 넘칠 수 있음(슬라이드당 40~90자 권장)")
        d = s.get("diagram")
        if d is not None:
            if not isinstance(d, dict) or d.get("type") not in SCENE_TYPES:
                problems.append(f"{tag}: diagram.type 은 {sorted(SCENE_TYPES)} 중 하나")
    if total_chars > 900:
        problems.append(f"내레이션 총 {total_chars}자 — 60초 이내 쇼츠는 300~600자 권장")
    return problems


# ───────────────────────── init ─────────────────────────

def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "short"


def safe_name(text: str, fallback: str = "") -> str:
    """macOS/URL에서 안전한 폴더·파일명(한글과 공백은 유지)."""
    s = re.sub(r'[/\\:*?"<>|\x00-\x1f]+', " ", str(text or ""))
    s = re.sub(r"\s+", " ", s).strip().strip(".")
    return s or fallback


def publish_path(script: dict, category: str = "", series: str = "", title: str = "") -> Path:
    cat = safe_name(category or script.get("category", ""), DEFAULT_CATEGORY)
    ser = safe_name(series or script.get("series", ""), "")
    fname = safe_name(title or script.get("filename", "") or script.get("topic", ""), "video")
    if fname.lower().endswith(".mp4"):
        fname = fname[:-4].rstrip()
    base = VIDEO_LIBRARY_DIR / cat / ser if ser else VIDEO_LIBRARY_DIR / cat
    return base / f"{fname}.mp4"


def cmd_init(args: argparse.Namespace) -> None:
    dest = Path(args.dir).expanduser().resolve()
    if dest.exists() and any(dest.iterdir()):
        die(f"이미 비어 있지 않은 폴더입니다: {dest}")
    shutil.copytree(TEMPLATE_DIR, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", "out", ".DS_Store"))
    script = read_json(dest / "script.json")
    changed = False
    if args.topic:
        script["topic"] = args.topic
        changed = True
    if args.category:
        script["category"] = args.category
        changed = True
    if args.series:
        script["series"] = args.series
        changed = True
    if changed:
        write_json(dest / "script.json", script)
    info(f"템플릿 복사: {dest}")
    info(f"최종 영상 저장 예정: {publish_path(script)}")
    if not args.no_install:
        info("npm install (1~2분)…")
        subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error"], cwd=dest, check=True)
    info("다음: script.json 을 주제에 맞게 고친 뒤 → shorts.py check → shorts.py tts")


# ───────────────────────── check ─────────────────────────

def cmd_check(args: argparse.Namespace) -> None:
    proj = project_dir(args.dir)
    script = read_json(proj / "script.json")
    problems = check_script(script)
    chars = sum(len(s.get("narration", "")) for s in script.get("slides", []))
    if problems:
        for p in problems:
            warn(p)
        die(f"검사 실패 {len(problems)}건 (내레이션 총 {chars}자)")
    info(f"검사 통과 — 슬라이드 {len(script['slides'])}장, 내레이션 총 {chars}자")


# ───────────────────────── voices ─────────────────────────

def load_voices(key: str, refresh: bool) -> list[dict]:
    if VOICE_CACHE.exists() and not refresh:
        return read_json(VOICE_CACHE)["voices"]
    code, payload, _ = http("GET", "/v3/voices", key)
    if code != 200:
        warn(explain_http_error(code, payload) + "\n  /v2/voices 로 재시도")
        code, payload, _ = http("GET", "/v2/voices", key)
        if code != 200:
            die(explain_http_error(code, payload))
    voices = json.loads(payload)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    write_json(VOICE_CACHE, {"fetchedAt": time.strftime("%Y-%m-%dT%H:%M:%S"), "voices": [
        {k: v[k] for k in ("voice_id", "voice_name", "models", "gender", "age", "use_cases") if k in v} for v in voices
    ]})
    os.chmod(VOICE_CACHE, 0o600)
    return read_json(VOICE_CACHE)["voices"]


def voice_names(v: dict) -> list[str]:
    n = v.get("voice_name")
    if isinstance(n, dict):
        return [str(x) for x in n.values()]
    return [str(n)]


def find_voice(voices: list[dict], name: str) -> dict | None:
    if name.startswith(("tc_", "uc_")):
        return next((v for v in voices if v["voice_id"] == name), None)
    low = name.lower()
    exact = [v for v in voices if any(n.lower() == low for n in voice_names(v))]
    return exact[0] if exact else None


def pick_model(voice: dict, wanted: str) -> tuple[str, list[str]]:
    models = {m["version"]: m.get("emotions", []) for m in voice.get("models", [])}
    if wanted != "auto":
        if wanted not in models:
            die(f"이 보이스는 {wanted} 미지원 — 지원: {sorted(models)}")
        return wanted, models[wanted]
    for m in MODEL_PREFERENCE:
        if m in models:
            return m, models[m]
    die(f"지원 모델을 찾지 못함: {sorted(models)}")
    raise AssertionError


def cmd_voices(args: argparse.Namespace) -> None:
    key = load_api_key()
    if not key:
        die(f"TYPECAST_API_KEY 가 없습니다. {ENV_FILE} 에 키를 넣어 주세요.")
    voices = load_voices(key, args.refresh)
    info(f"보이스 {len(voices)}개 (캐시: {VOICE_CACHE})")
    if args.find:
        low = args.find.lower()
        hits = [v for v in voices if any(low in n.lower() for n in voice_names(v))]
        for v in hits:
            models = ", ".join(f"{m['version']}({'/'.join(m.get('emotions', []))})" for m in v.get("models", []))
            print(f"  {v['voice_id']}  {' / '.join(voice_names(v))}  [{v.get('gender')}, {v.get('age')}]  {models}")
        if not hits:
            warn("일치하는 보이스 없음")


# ───────────────────────── tts ─────────────────────────

def typecast_body(text: str, voice_id: str, model: str, emotions: list[str], args: argparse.Namespace,
                  prev_text: str, next_text: str) -> dict:
    body: dict = {
        "voice_id": voice_id,
        "text": text,
        "model": model,
        "language": "kor",
        "output": {"volume": args.volume, "audio_pitch": args.pitch, "audio_tempo": args.tempo, "audio_format": "mp3"},
    }
    if model in ("ssfm-v30", "ssfm-v31"):
        if args.emotion == "smart":
            body["prompt"] = {"emotion_type": "smart", "previous_text": prev_text[:2000], "next_text": next_text[:2000]}
        else:
            preset = args.emotion if args.emotion in emotions else "normal"
            body["prompt"] = {"emotion_type": "preset", "emotion_preset": preset, "emotion_intensity": args.intensity}
    else:
        preset = args.emotion if args.emotion in emotions else "normal"
        body["prompt"] = {"emotion_preset": preset, "emotion_intensity": args.intensity}
    return body


def synth_typecast(body: dict, out_mp3: Path) -> list[dict]:
    key = load_api_key()
    assert key
    code, payload, ctype = http("POST", "/v1/text-to-speech/with-timestamps", key, body, "granularity=word")
    if code == 200 and "json" in ctype:
        res = json.loads(payload)
        out_mp3.write_bytes(base64.b64decode(res["audio"]))
        return [{"text": w["text"], "start": round(float(w["start"]), 3), "end": round(float(w["end"]), 3)}
                for w in (res.get("words") or [])]
    if code in (404, 405):  # 타임스탬프 엔드포인트가 없으면 일반 TTS 로
        warn("with-timestamps 미지원 — 일반 TTS 로 생성(자막은 글자 수 비례)")
        code, payload, ctype = http("POST", "/v1/text-to-speech", key, body)
        if code == 200:
            out_mp3.write_bytes(payload)
            return []
    die(explain_http_error(code, payload))
    raise AssertionError


def synth_edge(text: str, voice: str, tempo: float, out_mp3: Path) -> list[dict]:
    rate = f"{round((tempo - 1) * 100):+d}%"
    words_json = out_mp3.with_suffix(".words.json")
    helper = Path(__file__).with_name("edge_tts_words.py")
    if shutil.which("uv"):
        r = subprocess.run(["uv", "run", "--quiet", "--no-project", "--with", "edge-tts", "python", "-I", str(helper),
                            "--voice", voice, "--rate", rate, "--text", text, "--out", str(out_mp3), "--words", str(words_json)],
                           capture_output=True, text=True)
        if r.returncode == 0 and out_mp3.exists():
            words = read_json(words_json)["words"] if words_json.exists() else []
            words_json.unlink(missing_ok=True)
            return words
        warn(f"edge-tts(단어 타임스탬프) 실패 — CLI로 재시도: {r.stderr.strip()[-300:]}")
    if not shutil.which("uvx"):
        die("edge-tts 를 쓰려면 uv(uvx)가 필요합니다: brew install uv")
    subprocess.run(["uvx", "edge-tts", "--voice", voice, f"--rate={rate}", "--text", text, "--write-media", str(out_mp3)],
                   check=True, capture_output=True)
    return []


def synth_silent(text: str, tempo: float, out_mp3: Path) -> list[dict]:
    """크레딧 없이 레이아웃·타이밍을 미리 보는 무음 오디오(한국어 약 7.5자/초 가정)."""
    dur = max(1.5, len(text) / (7.5 * tempo) + 0.4)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{dur:.2f}", "-c:a", "libmp3lame", "-b:a", "64k", str(out_mp3)], check=True)
    return []


def cmd_tts(args: argparse.Namespace) -> None:
    need("ffmpeg"); need("ffprobe")
    proj = project_dir(args.dir)
    script = read_json(proj / "script.json")
    problems = check_script(script)
    if problems and not args.skip_check:
        for p in problems:
            warn(p)
        die("script.json 검사 실패 — 고치거나 --skip-check")

    slides = script["slides"]
    provider = args.provider
    key = load_api_key()
    if provider == "auto":
        provider = "typecast" if key else "edge"
        if not key:
            warn("TYPECAST_API_KEY 없음 → edge-tts 로 대체")
    if provider == "typecast" and not key and not args.dry_run:
        die(f"TYPECAST_API_KEY 가 없습니다. {ENV_FILE} 에 넣거나 --provider edge")

    voice_id, voice_label, model, emotions = "", EDGE_VOICE, "edge", []
    if provider == "typecast" and key:
        voices = load_voices(key, False)
        voice = find_voice(voices, args.voice)
        if not voice:
            voices = load_voices(key, True)
            voice = find_voice(voices, args.voice)
        if not voice:
            die(f"보이스 '{args.voice}' 를 찾지 못함 — shorts.py voices --find <이름>")
        voice_id = voice["voice_id"]
        voice_label = " / ".join(voice_names(voice))
        model, emotions = pick_model(voice, args.model)
    elif provider == "edge":
        voice_label = args.edge_voice
    elif provider == "silent":
        voice_label, model = "(무음 미리보기)", "silent"

    audio_dir = proj / "public" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    plan = []
    for i, s in enumerate(slides):
        text = s["narration"].strip()
        prev_text = slides[i - 1]["narration"] if i > 0 else ""
        next_text = slides[i + 1]["narration"] if i + 1 < len(slides) else ""
        if provider == "typecast":
            body = typecast_body(text, voice_id, model, emotions, args, prev_text, next_text)
            sig_src = json.dumps(body, ensure_ascii=False, sort_keys=True)
        else:
            body = None
            sig_src = json.dumps([provider, args.edge_voice if provider == "edge" else "", args.tempo, text], ensure_ascii=False)
        sig = hashlib.sha256(sig_src.encode()).hexdigest()[:16]
        mp3 = audio_dir / f"slide{i + 1}.mp3"
        meta_path = audio_dir / f"slide{i + 1}.json"
        cached = (not args.force) and mp3.exists() and meta_path.exists() and read_json(meta_path).get("sig") == sig
        plan.append((i, s, text, body, sig, mp3, meta_path, cached))

    billable = sum(len(t) for (_, _, t, _, _, _, _, c) in plan if not c) if provider == "typecast" else 0
    info(f"TTS: {provider} · 보이스 {voice_label}{' · ' + model if provider == 'typecast' else ''} · tempo {args.tempo}")
    for (i, _, text, _, _, _, _, cached) in plan:
        print(f"  slide{i + 1}: {len(text):>3}자 {'(캐시 — 재생성 안 함)' if cached else ''}")
    if provider == "typecast":
        info(f"이번에 쓸 Typecast 크레딧(글자 수): {billable}자  ※ 무료 플랜 월 15,000자")
    if args.dry_run:
        info("--dry-run: 생성하지 않고 종료")
        return

    for (i, s, text, body, sig, mp3, meta_path, cached) in plan:
        if cached:
            continue
        info(f"slide{i + 1} 생성 중…")
        if provider == "typecast":
            words = synth_typecast(body, mp3)
        else:
            words = synth_silent(text, args.tempo, mp3) if provider == "silent" else synth_edge(text, args.edge_voice, args.tempo, mp3)
        write_json(meta_path, {"sig": sig, "provider": provider, "voice": voice_label, "model": model, "words": words})

    # 길이 실측 + 타이밍 계산
    out_slides = []
    cursor = 0.0
    inputs: list[str] = []
    filters: list[str] = []
    for n, (i, s, text, _, _, mp3, meta_path, _) in enumerate(plan):
        audio_dur = round(ffprobe_duration(mp3), 3)
        is_last = n == len(plan) - 1
        dur = round(audio_dur + (args.tail if is_last else args.gap), 3)
        words = read_json(meta_path).get("words", [])
        slide_out = {k: v for k, v in s.items()}
        slide_out.update({
            "id": f"slide{i + 1}",
            "audio": f"audio/slide{i + 1}.mp3",
            "start": round(cursor, 3),
            "duration": dur,
            "audioDuration": audio_dur,
            "words": words,
        })
        out_slides.append(slide_out)
        inputs += ["-i", str(mp3)]
        filters.append(f"[{n}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=mono,apad=whole_dur={dur}[a{n}]")
        cursor += dur

    total = round(cursor, 3)
    full = proj / "public" / "full.mp3"
    concat = "".join(f"[a{n}]" for n in range(len(plan))) + f"concat=n={len(plan)}:v=0:a=1[out]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters + [concat]),
                    "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", str(full)], check=True)
    full_dur = ffprobe_duration(full)

    storyboard = {
        "topic": script.get("topic", ""),
        "footer": script.get("footer", script.get("topic", "")),
        "width": 1080, "height": 1920, "fps": 30,
        "totalDuration": total,
        "fullAudio": "full.mp3",
        "tts": {"provider": provider, "voice": voice_label, "model": model, "tempo": args.tempo, "gap": args.gap},
        "slides": out_slides,
    }
    write_json(proj / "public" / "storyboard.json", storyboard)
    has_words = all(s["words"] for s in out_slides)
    info(f"full.mp3 {full_dur:.2f}s (계획 {total:.2f}s) · storyboard.json 작성 · 단어 타임스탬프 {'있음' if has_words else '일부 없음(글자 수 비례로 근사)'}")
    if abs(full_dur - total) > 0.15:
        warn("full.mp3 길이가 계획과 0.15s 이상 다릅니다 — 자막 싱크를 스틸/영상으로 확인하세요")
    info("다음: shorts.py stills <dir> → 눈으로 확인 → shorts.py render <dir>")


# ───────────────────────── stills / render / verify ─────────────────────────

def storyboard_of(proj: Path) -> dict:
    sb = proj / "public" / "storyboard.json"
    if not sb.exists():
        die("public/storyboard.json 이 없습니다 — 먼저 shorts.py tts")
    return read_json(sb)


def contact_sheet(pngs: list[Path], out: Path) -> None:
    if not pngs:
        return
    cols = min(len(pngs), 4)
    rows = (len(pngs) + cols - 1) // cols
    inputs: list[str] = []
    for p in pngs:
        inputs += ["-i", str(p)]
    scaled = "".join(f"[{i}:v]scale=360:640[s{i}];" for i in range(len(pngs)))
    pad = len(pngs) < cols * rows
    layout = "|".join(f"{(i % cols) * 360}_{(i // cols) * 640}" for i in range(len(pngs)))
    stack = "".join(f"[s{i}]" for i in range(len(pngs)))
    if len(pngs) == 1:
        graph = f"{scaled}[s0]copy[out]"
    else:
        graph = f"{scaled}{stack}xstack=inputs={len(pngs)}:layout={layout}" + (":fill=black" if pad else "") + "[out]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", graph, "-map", "[out]",
                    "-frames:v", "1", str(out)], check=True)


def cmd_stills(args: argparse.Namespace) -> None:
    proj = project_dir(args.dir)
    sb = storyboard_of(proj)
    fps = sb["fps"]
    out_dir = proj / "out" / "stills"
    out_dir.mkdir(parents=True, exist_ok=True)
    pngs = []
    props = json.dumps({"guides": bool(args.guides)})
    for n, s in enumerate(sb["slides"], 1):
        # 등장 모션이 끝나고 자막이 절반쯤 지난 시점
        frame = round((s["start"] + min(s["duration"] * args.at, s["duration"] - 0.4)) * fps)
        png = out_dir / f"slide-{n:02d}.png"
        info(f"still slide{n} @ frame {frame}")
        subprocess.run(["npx", "remotion", "still", "src/index.ts", COMPOSITION_ID, str(png), f"--frame={frame}",
                        f"--props={props}", "--log=error"], cwd=proj, check=True)
        pngs.append(png)
    sheet = out_dir / "contact-sheet.png"
    contact_sheet(pngs, sheet)
    info(f"스틸 {len(pngs)}장: {out_dir}  · 한눈에 보기: {sheet}")
    info("확인할 것: 한글 깨짐(□), 제목·자막 넘침, 안전영역(y 168~1330) 밖 핵심 내용, 다이어그램 겹침")


def cmd_render(args: argparse.Namespace) -> None:
    proj = project_dir(args.dir)
    storyboard_of(proj)
    script = read_json(proj / "script.json")
    out = proj / "out" / "video.mp4"
    info("렌더 중… (30초 영상 기준 1~3분)")
    subprocess.run(["npx", "remotion", "render", "src/index.ts", COMPOSITION_ID, str(out), "--codec=h264",
                    "--log=error"], cwd=proj, check=True)
    args.video = str(out)
    cmd_verify(args)
    if not getattr(args, "no_publish", False):
        dest = Path(args.out).expanduser().resolve() if getattr(args, "out", None) else publish_path(
            script,
            category=getattr(args, "category", ""),
            series=getattr(args, "series", ""),
            title=getattr(args, "title", ""),
        )
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out, dest)
        info(f"라이브러리 저장: {dest}")


def cmd_verify(args: argparse.Namespace) -> None:
    need("ffprobe"); need("ffmpeg")
    proj = project_dir(args.dir)
    sb = storyboard_of(proj)
    video = Path(args.video) if getattr(args, "video", None) else proj / "out" / "video.mp4"
    if not video.exists():
        die(f"영상이 없습니다: {video}")
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                                      capture_output=True, text=True, check=True).stdout)
    v = next((s for s in probe["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
    dur = float(probe["format"]["duration"])
    checks = [
        ("해상도 1080x1920", bool(v) and v["width"] == 1080 and v["height"] == 1920, f"{v and v['width']}x{v and v['height']}"),
        ("30fps", bool(v) and v["r_frame_rate"] in ("30/1", "30000/1000"), v and v["r_frame_rate"]),
        ("오디오 스트림", a is not None, a and a.get("codec_name")),
        ("재생시간 ≈ storyboard", abs(dur - sb["totalDuration"]) < 0.2, f"{dur:.2f}s / 계획 {sb['totalDuration']:.2f}s"),
    ]
    ok = True
    for name, passed, detail in checks:
        print(f"  {'✓' if passed else '✗'} {name}: {detail}")
        ok &= passed
    frames_dir = proj / "out" / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    pngs = []
    for n, s in enumerate(sb["slides"], 1):
        t = s["start"] + s["duration"] * 0.6
        png = frames_dir / f"slide-{n:02d}.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(png)], check=True)
        pngs.append(png)
    contact_sheet(pngs, frames_dir / "contact-sheet.png")
    info(f"영상 프레임 추출: {frames_dir}/contact-sheet.png — 눈으로 한글·레이아웃 확인")
    if not ok:
        die("검증 실패 항목이 있습니다")
    info(f"검증 통과: {video}")


# ───────────────────────── main ─────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(prog="shorts.py", description="9:16 교육 쇼츠 제작 CLI (Typecast/edge-tts + Remotion)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="템플릿으로 새 프로젝트 생성")
    p.add_argument("dir", nargs="?", help="작업 폴더(기본 ~/dev/ray/ai-playground/shorts-projects/YYYY-MM-DD-<slug>)")
    p.add_argument("--topic", default="", help="영상 주제(기본 MP4 파일명으로 사용)")
    p.add_argument("--category", default="", help="1단계 폴더 = 카테고리 레일 (기본 '일반')")
    p.add_argument("--series", default="", help="(선택) 2단계 폴더 = 시리즈명")
    p.add_argument("--slug", default="")
    p.add_argument("--no-install", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("check", help="script.json 검사")
    p.add_argument("dir")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("voices", help="Typecast 보이스 조회·캐시")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--find", default=DEFAULT_VOICE_NAME)
    p.set_defaults(func=cmd_voices)

    p = sub.add_parser("tts", help="슬라이드별 TTS → full.mp3 + storyboard.json")
    p.add_argument("dir")
    p.add_argument("--provider", choices=["auto", "typecast", "edge", "silent"], default="auto")
    p.add_argument("--voice", default=DEFAULT_VOICE_NAME, help="Typecast 보이스 이름 또는 voice_id (기본 필재)")
    p.add_argument("--model", default="auto", help="auto(v31>v30>v21) | ssfm-v31 | ssfm-v30 | ssfm-v21")
    p.add_argument("--emotion", default="normal", help="normal|happy|sad|angry|toneup|tonedown|whisper|smart")
    p.add_argument("--intensity", type=float, default=1.0)
    p.add_argument("--tempo", type=float, default=1.08)
    p.add_argument("--pitch", type=int, default=0)
    p.add_argument("--volume", type=int, default=100)
    p.add_argument("--gap", type=float, default=0.25, help="슬라이드 사이 무음(초)")
    p.add_argument("--tail", type=float, default=0.6, help="마지막 슬라이드 뒤 여백(초)")
    p.add_argument("--edge-voice", default=EDGE_VOICE)
    p.add_argument("--dry-run", action="store_true", help="글자 수(크레딧)만 출력")
    p.add_argument("--force", action="store_true", help="캐시 무시하고 모두 재생성")
    p.add_argument("--skip-check", action="store_true")
    p.set_defaults(func=cmd_tts)

    p = sub.add_parser("stills", help="슬라이드별 스틸 PNG")
    p.add_argument("dir")
    p.add_argument("--guides", action="store_true", help="안전영역 가이드선 표시")
    p.add_argument("--at", type=float, default=0.7, help="슬라이드 내 위치 비율(0~1)")
    p.set_defaults(func=cmd_stills)

    p = sub.add_parser("render", help="MP4 렌더 + verify + ~/dev/video 라이브러리 저장")
    p.add_argument("dir")
    p.add_argument("--category", default="", help="1단계 폴더 오버라이드(기본 script.json의 category)")
    p.add_argument("--series", default="", help="2단계 폴더 오버라이드(기본 script.json의 series)")
    p.add_argument("--title", default="", help="파일명 제목 오버라이드(기본 script.json의 filename/topic)")
    p.add_argument("--out", default=None, help="최종 MP4 저장 경로 직접 지정")
    p.add_argument("--no-publish", action="store_true", help="~/dev/video 로 복사하지 않음")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("verify", help="렌더 결과 검사")
    p.add_argument("dir")
    p.add_argument("--video", default=None)
    p.set_defaults(func=cmd_verify)

    args = ap.parse_args()
    if args.cmd == "init" and not args.dir:
        slug = args.slug or slugify(args.topic)
        args.dir = str(PROJECTS_DIR / f"{date.today():%Y-%m-%d}-{slug}")
    args.func(args)


if __name__ == "__main__":
    main()
