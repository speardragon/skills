#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""post.json 초안 생성과 자동 점검 — 누가 실행해도 같은 출발점과 같은 합격선.

사용:
  uv run post.py doctor                       # 실행 환경 점검
  uv run post.py draft <post-dir> --topic "겨울 비니" --title "귀부터 따뜻하게,|겨울 비니 모음" \\
      --items 01-lazyz,02-meenderi,03-plz,04-levar,05-michiko [--cover 05-michiko/g01.jpg] [--preset classic]
  uv run post.py check <post-dir>             # 렌더 후 점검. "통과"가 나와야 완료
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import BRAND_FONTS, CHROME_CANDIDATES, FONTS, PRESET_ORDER, PRESETS, preset_of, resolve_style  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
PHOTO_COUNTS = [3, 2, 3, 2, 3]  # 슬라이드별 목표 사진 수 — 장수가 섞여야 배치가 단조롭지 않음
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⬀-⯿]")


def clean_name(name: str) -> str:
    """상품 페이지 이름에서 판매용 군더더기만 걷어냄. 뜻은 바꾸지 않음."""
    s = name.strip()
    s = re.sub(r"\s*\[([^\]]+)\]\s*$", r" (\1)", s)         # 끝의 [헤더 올리브]는 색상 — 무신사 표기
    s = re.sub(r"\[[^\]]*\]", " ", s)                      # [2차] [29CM 단독]
    s = re.sub(r"^\s*(\([^)]*\)\s*)+", " ", s)              # 앞머리 (uni) (3차 리오더)
    s = re.sub(r"\s+[A-Z]{0,4}\d[A-Z0-9-]{5,}\s*$", "", s)  # 끝에 붙은 품번
    s = re.sub(r"\s*\(?\b\d+\s*(?:색상|colors?|c)\)?\s*$", "", s, flags=re.I)  # (3색상), 3color
    m = re.search(r"\s*\(([^)]+)\)\s*$", s)                 # 끝 괄호는 색상·옵션
    if m:
        s = s[: m.start()] + " · " + m.group(1)
    s = re.sub(r"\s*(?:_|\s-\s|,\s)\s*(?=[^_,-]*$)", " · ", s)  # 마지막 구분자 → 가운뎃점
    s = re.sub(r"\s+", " ", s).strip(" ·")
    head, sep, tail = s.rpartition(" · ")
    if sep and tail.isascii() and tail.islower():
        s = head + sep + tail.title()                       # charcoal → Charcoal
    return s


def plain_background(path: Path) -> bool:
    """테두리가 밝은 단색이면 흰 배경 컷 — 잘리지 않게 contain으로 넣음."""
    im = Image.open(path).convert("RGB").resize((100, 100))
    px = im.load()
    border = [(x, y) for x in range(100) for y in range(100) if x < 5 or x > 94 or y < 5 or y > 94]
    ok = sum(1 for x, y in border if min(px[x, y]) >= 225 and max(px[x, y]) - min(px[x, y]) <= 18)
    return ok / len(border) >= 0.9


def vivid_ratio(path: Path) -> float:
    """채도 높은 화소 비율(0~1). 기존 채널 표지는 0.06 이하, 원색 배경 컷은 0.25 이상."""
    data = Image.open(path).convert("HSV").resize((64, 64)).tobytes()
    return sum(1 for i in range(0, len(data), 3) if data[i + 1] > 150 and data[i + 2] > 90) / (64 * 64)


VIVID_LIMIT = 0.25


def product_key(url: str | None) -> str:
    """사이트와 상품 번호만 남긴 비교용 키 — 같은 상품의 주소 표기가 달라도 같게."""
    if not url:
        return ""
    site = "29cm" if "29cm" in url else ("musinsa" if "musinsa" in url else ("ikea" if "ikea" in url else url))
    nums = re.findall(r"\d{5,}", url.split("?")[0])
    return f"{site}:{nums[-1]}" if nums else url.split("?")[0].rstrip("/")


def other_posts(post_dir: Path) -> list[tuple[str, dict]]:
    out = []
    for p in sorted(post_dir.parent.glob("*/post.json"), reverse=True):
        if p.parent.resolve() == post_dir.resolve():
            continue
        try:
            out.append((p.parent.name, json.loads(p.read_text())))
        except json.JSONDecodeError:
            pass
    return out


def next_preset(post_dir: Path) -> str:
    """직전 게시물 다음 순서의 프리셋 — 같은 스타일이 연달아 나오지 않게."""
    for slug, d in other_posts(post_dir):
        last = preset_of(resolve_style(d.get("style", {}), slug))
        if last in PRESET_ORDER:
            return PRESET_ORDER[(PRESET_ORDER.index(last) + 1) % len(PRESET_ORDER)]
        break
    return PRESET_ORDER[0]


def cmd_doctor(a: argparse.Namespace) -> None:
    rows = []
    rows.append(("Chrome", any(Path(c).exists() for c in CHROME_CANDIDATES), "카드 렌더에 필요 — Google Chrome 설치"))
    rows.append(("aside CLI", shutil.which("aside") is not None, "상품 검색·수집에 필요 — Aside 브라우저 설치 후 실행"))
    rows.append(("uv", shutil.which("uv") is not None, "스크립트 실행에 필요"))
    for f in ["PretendardVariable.woff2", "Gelasio.ttf", "Besley.ttf", "CormorantGaramond.ttf", "GowunBatang-Regular.ttf", "Outfit.ttf"]:
        rows.append((f"서체 {f}", (FONTS / f).exists(), "assets/fonts에 있어야 함"))
    sysfont = Path("/System/Library/Fonts/Supplemental")
    for f in ["Georgia.ttf", "Times New Roman.ttf"]:
        rows.append((f"시스템 서체 {f}", (sysfont / f).exists(), "없으면 Gelasio로 대체되어 글자 모양이 조금 달라짐"))
    bad = 0
    for name, ok, hint in rows:
        print(f"{'정상' if ok else '문제'}  {name}" + ("" if ok else f" — {hint}"))
        bad += 0 if ok else 1
    print("결과:", "정상" if not bad else f"문제 {bad}개")


def cmd_draft(a: argparse.Namespace) -> None:
    post_dir = Path(a.post_dir).resolve()
    out = post_dir / "post.json"
    if out.exists() and not a.force:
        sys.exit(f"{out} 이미 있음 — 덮어쓰려면 --force (손본 내용이 사라짐)")
    title = [t.strip() for t in a.title.split("|")]
    if len(title) != 2:
        sys.exit('--title은 "첫 줄|둘째 줄" 형식')
    preset = a.preset or next_preset(post_dir)
    prev = other_posts(post_dir)
    why = "직접 지정" if a.preset else (f"직전 게시물 {prev[0][0]} 다음 순서" if prev else "첫 게시물이라 기본 순서의 첫 번째")
    if preset not in PRESETS:
        sys.exit(f"--preset 가능한 값: {', '.join(PRESET_ORDER)}")
    items = []
    for i, name in enumerate([x.strip() for x in a.items.split(",") if x.strip()]):
        d = post_dir / "sources" / name
        info_path = d / "info.json"
        if not info_path.exists():
            sys.exit(f"{info_path} 없음 — shop.py product를 먼저 실행")
        info = json.loads(info_path.read_text())
        files = [d / f for f in info.get("files", []) if (d / f).exists()]
        if not files:
            sys.exit(f"{d}에 사진 없음")
        plain = {f: plain_background(f) for f in files}
        size = {f: min(Image.open(f).size) for f in files}
        small = [f.name for f in files if size[f] < 600]
        usable = [f for f in files if size[f] >= 600] or files   # 600px 미만은 큰 칸에서 흐려짐
        loud = [f.name for f in usable if vivid_ratio(f) >= VIVID_LIMIT]
        calm = [f for f in usable if f.name not in loud]
        usable = calm + [f for f in usable if f.name in loud] if calm else usable   # 원색 강한 컷은 뒤로
        scenes = [f for f in usable if not plain[f]]
        hero = scenes[0] if scenes else usable[0]
        rest = [f for f in usable if f != hero]
        target = PHOTO_COUNTS[i % len(PHOTO_COUNTS)]
        picks = [hero] + rest[: target - 1]
        photos = []
        for f in picks:
            ph = {"file": str(f.relative_to(post_dir))}
            if plain[f]:
                ph["fit"] = "contain"
            photos.append(ph)
        brand = info.get("series") or info.get("brandEn") or info.get("brandKo") or ""
        cleaned = clean_name(info.get("name") or "")
        if info.get("series"):
            cleaned = clean_name(re.sub(rf"^{re.escape(info['series'])}\s+[가-힣]+\s*", "", info.get("name") or ""))
        print(f"  {i + 1:02d} {brand} | {info.get('name')}  →  {cleaned} | 정가 {info.get('listPrice')} | 사진 {len(photos)}장")
        if small:
            print(f"     해상도 낮아 뺀 사진: {', '.join(small)}")
        if loud:
            print(f"     원색이 강해 뒤로 미룬 사진: {', '.join(loud)}")
        if len(cleaned) > 40:
            print(f"     주의: 상품명 {len(cleaned)}자 — 40자 안으로 직접 줄일 것 (핵심 품목명만 남기고 수식어를 뺀다. 뜻은 바꾸지 않는다)")
        site = "29cm" if "29cm" in (info.get("url") or "") else ("musinsa" if "musinsa" in (info.get("url") or "") else "ikea")
        items.append({
            "brand": brand, "name": cleaned, "price": info.get("listPrice"),
            "source": {"site": site, "url": info.get("url"), "checkedAt": info.get("checkedAt"), "soldOut": info.get("soldOut", False), "dir": f"sources/{name}"},
            "photos": photos,
        })
    cover_file = None
    if a.cover:
        cover_file = f"sources/{a.cover}" if not a.cover.startswith("sources/") else a.cover
    else:
        for it in items:
            if it["photos"][0].get("fit") != "contain":
                cover_file = it["photos"][0]["file"]
                break
        cover_file = cover_file or items[0]["photos"][0]["file"]
    post = {
        "topic": a.topic,
        "style": {"preset": preset},
        "cover": {"file": cover_file, "focus": [0.5, 0.3], "title": title},
        "items": items,
        "caption": "",
    }
    out.write_text(json.dumps(post, ensure_ascii=False, indent=2) + "\n")
    print(f"초안 저장: {out} (스타일 {preset} — {why})")
    print("다음: 사진·표지·상품명을 눈으로 확인해 손보고, caption을 채운 뒤 render.py → post.py check")


def cmd_check(a: argparse.Namespace) -> None:
    post_dir = Path(a.post_dir).resolve()
    post = json.loads((post_dir / "post.json").read_text())
    style = resolve_style(post.get("style", {}), post_dir.name)
    errors: list[str] = []
    warns: list[str] = []
    today = datetime.date.today()

    # 스타일
    if style.get("brandFont") not in BRAND_FONTS:
        errors.append(f"style.brandFont '{style.get('brandFont')}' — 가능한 값: {', '.join(BRAND_FONTS)}")
    if not preset_of(style):
        warns.append("style이 프리셋 밖의 조합 — 채널에 없던 조합이니 의도한 것인지 확인")
    others = other_posts(post_dir)
    if others:
        prev = preset_of(resolve_style(others[0][1].get("style", {}), others[0][0]))
        if prev and prev == preset_of(style):
            warns.append(f"직전 게시물({others[0][0]})과 같은 스타일 '{prev}' — 다른 프리셋 권장")

    # 표지
    cover = post.get("cover", {})
    title = cover.get("title") or []
    if not isinstance(title, list) or len(title) != 2:
        errors.append("cover.title은 두 줄 배열이어야 함")
    else:
        for line in title:
            if len(line) > 18:
                errors.append(f"표지 제목 '{line}' {len(line)}자 — 18자 이하로")
            elif len(line) > 15:
                warns.append(f"표지 제목 '{line}' {len(line)}자 — 15자를 넘으면 글자가 작아짐")
    if not (post_dir / cover.get("file", "")).is_file():
        errors.append(f"표지 사진 없음: {cover.get('file')}")
    else:
        cw, ch = Image.open(post_dir / cover["file"]).size
        if cover.get("crop"):
            x0, y0, x1, y1 = cover["crop"]
            cw, ch = cw * (x1 - x0), ch * (y1 - y0)
        eff = min(cw, ch) / max(float(cover.get("zoom", 1.0)), 1.0)
        if eff < 750:
            warns.append(f"표지 사진이 흐려짐 — 쓰이는 영역이 약 {eff:.0f}px (crop·zoom 반영). 더 큰 컷을 쓰거나 zoom을 줄일 것")

    # 상품
    items = post.get("items", [])
    if len(items) != 5:
        (errors if len(items) < 4 or len(items) > 6 else warns).append(f"상품 {len(items)}개 — 기본은 5개")
    brands = [str(i.get("brand", "")).lower() for i in items]
    for b in {b for b in brands if brands.count(b) > 1}:
        warns.append(f"브랜드 '{b}'가 여러 번 — 가능하면 겹치지 않게")
    past = (SKILL / "references" / "past-posts.md").read_text() if (SKILL / "references" / "past-posts.md").exists() else ""
    past_lines = [ln.lower() for ln in past.splitlines() if ln.startswith("- ")]
    used_urls = {product_key(it.get("source", {}).get("url")): slug for slug, d in others for it in d.get("items", [])}
    cover_ok = False
    singles: list[str] = []
    for n, it in enumerate(items, 2):
        tag = f"{n:02d}.png {it.get('brand', '?')}"
        if not it.get("brand") or not it.get("name"):
            errors.append(f"{tag}: brand·name 비어 있음")
        name = " ".join(it["name"]) if isinstance(it.get("name"), list) else str(it.get("name", ""))
        if len(name) > 40:
            warns.append(f"{tag}: 상품명 {len(name)}자 — 40자를 넘으면 두 줄이 됨")
        if not isinstance(it.get("price"), int) or it["price"] <= 0:
            errors.append(f"{tag}: price가 정수가 아님 — 상품 페이지에서 확인한 정가를 넣을 것")
        src = it.get("source", {})
        if not src.get("url"):
            errors.append(f"{tag}: source.url 없음 — 출처 없는 상품은 실을 수 없음")
        elif product_key(src["url"]) in used_urls:
            errors.append(f"{tag}: 이전 게시물 {used_urls[product_key(src['url'])]}에 실린 상품")
        # 가격·품절·확인일은 손으로 적은 값이 아니라 수집 기록(info.json)을 기준으로 봄
        info_path = post_dir / src.get("dir", "_") / "info.json"
        if not info_path.is_file():
            errors.append(f"{tag}: source.dir의 수집 기록(info.json) 없음 — shop.py product로 받은 상품만 실을 수 있음")
            info = {}
        else:
            info = json.loads(info_path.read_text())
            if product_key(info.get("url")) != product_key(src.get("url")):
                errors.append(f"{tag}: source.url이 수집 기록의 상품과 다름")
            if info.get("soldOut"):
                errors.append(f"{tag}: 품절 상품")
            if info.get("listPrice"):
                if it.get("price") != info["listPrice"]:
                    errors.append(f"{tag}: price {it.get('price')} ≠ 수집한 정가 {info['listPrice']}")
            elif src.get("priceConfirmedBy") != "user":
                errors.append(f"{tag}: 정가를 수집하지 못한 상품 — 빼거나, 사용자가 직접 확인해 준 값이면 source에 \"priceConfirmedBy\": \"user\"를 적을 것")
            try:
                age = (today - datetime.date.fromisoformat(info.get("checkedAt", ""))).days
                if age > 3:
                    warns.append(f"{tag}: 가격 확인이 {age}일 전 — shop.py product를 다시 실행해 갱신 권장")
            except ValueError:
                errors.append(f"{tag}: 수집 기록에 확인일 없음 — shop.py product 다시 실행")
        if it.get("salePrice") and not style.get("showSale"):
            warns.append(f"{tag}: salePrice가 있지만 style.showSale이 꺼져 있어 정가만 찍힘")
        brand_l = str(it.get("brand", "")).lower()
        for ln in past_lines:
            if brand_l and ln.startswith(f"- {brand_l} —"):
                tokens = [t for t in re.split(r"[\s·_,()-]+", name.lower()) if len(t) >= 3]
                if tokens and sum(1 for t in tokens if t in ln) >= max(2, len(tokens) // 2):
                    warns.append(f"{tag}: 예전 게시물에 실린 상품과 비슷함 — {ln[2:60]}")
        photos = it.get("photos", [])
        if not 1 <= len(photos) <= 6:
            errors.append(f"{tag}: 사진 {len(photos)}장")
        elif len(photos) == 1:
            singles.append(tag)
        for i, ph in enumerate(photos):
            f = post_dir / ph.get("file", "")
            if not f.is_file():
                errors.append(f"{tag}: 사진 없음 {ph.get('file')}")
                continue
            w, h = Image.open(f).size
            v = vivid_ratio(f)
            if v >= VIVID_LIMIT:
                warns.append(f"{tag}: {f.name}의 원색 비율 {round(v * 100)}% — 기존 채널 사진은 6% 이하. 톤이 튀지 않는지 확인하고, 튀면 다른 컷으로")
            if i == 0 and min(w, h) < 600:
                warns.append(f"{tag}: 큰 사진 해상도 {w}x{h} — 600px 미만은 흐려 보임")
            if ph.get("file") == cover.get("file"):
                cover_ok = True
    if len(singles) > 1:
        warns.append(f"사진 1장 슬라이드가 {len(singles)}개 ({', '.join(singles)}) — 다섯 중 한 번까지만 권장")
    if items and not cover_ok:
        warns.append("표지 사진이 내지 사진 중에 없음 — 채널은 내지 컷을 표지로 다시 씀")
    counts = {len(i.get("photos", [])) for i in items}
    if len(items) >= 4 and len(counts) == 1:
        warns.append(f"모든 슬라이드가 사진 {counts.pop()}장 — 장수를 섞으면 배치가 덜 단조로움")

    # 캡션
    cap = post.get("caption") or ""
    if not cap.strip("⠀\n "):
        errors.append("caption 비어 있음")
    else:
        if not cap.startswith("⠀\n"):
            errors.append("caption 첫 줄은 공백 문자 ⠀(U+2800) 하나여야 함")
        if "#" in cap:
            errors.append("caption에 해시태그 — 채널은 쓰지 않음")
        body = [ln for ln in cap.split("\n")[1:] if ln.strip() and not ln.startswith("※")]
        if len(body) > 4:
            warns.append(f"caption 본문 {len(body)}줄 — 두세 줄이 채널 호흡")
        n_emoji = len(EMOJI.findall(cap))
        if n_emoji == 0 or n_emoji > 3:
            warns.append(f"caption 이모지 {n_emoji}개 — 한두 개 권장")
        if style.get("showSale") and "※" not in cap:
            errors.append("할인가를 실었는데 caption에 가격 기준 주석(※)이 없음")
        if not style.get("showSale") and "※" in cap:
            warns.append("정가만 실었는데 caption에 가격 기준 주석(※)이 있음")

    # 렌더 결과
    slides = sorted((post_dir / "slides").glob("[0-9][0-9].png"))
    if len(slides) != len(items) + 1:
        errors.append(f"slides {len(slides)}장 — 표지 포함 {len(items) + 1}장이어야 함 (render.py 실행)")
    for sp in slides:
        if Image.open(sp).size != (1080, 1440):
            errors.append(f"{sp.name}: 크기가 1080x1440이 아님")
        if sp.stat().st_mtime < (post_dir / "post.json").stat().st_mtime:
            errors.append(f"{sp.name}: post.json보다 오래됨 — 다시 렌더")
            break
    rp = post_dir / "build" / "report.json"
    if rp.is_file():
        rep = json.loads(rp.read_text())
        base = BRAND_FONTS.get(style.get("brandFont", "georgia"), {}).get("size", 50)
        for key, sl in rep.get("slides", {}).items():
            t = sl.get("text", {})
            b, ti = t.get("brand"), t.get("title")
            if b and b.get("wrapped"):
                warns.append(f"{key}.png: 브랜드명이 두 줄로 넘어감")
            elif b and b.get("fontSize") and b["fontSize"] < base * 0.72:
                warns.append(f"{key}.png: 브랜드명 글자가 {b['fontSize']:.0f}px로 줄어듦 (기본 {base}px)")
            if ti and (ti.get("wrapped") or (ti.get("fontSize") or 84) < 66):
                warns.append(f"{key}.png: 표지 제목이 {ti.get('fontSize'):.0f}px로 줄어듦 — 제목을 짧게")
            for i, k in enumerate(sl.get("kept", [])):
                if k < 0.72:
                    warns.append(f"{key}.png: {i + 1}번째 사진이 {round((1 - k) * 100)}% 잘림 — focus·crop·layout 조정")
    else:
        errors.append("build/report.json 없음 — render.py 실행")

    for e in errors:
        print("오류 ", e)
    for w in warns:
        print("주의 ", w)
    if errors:
        print(f"결과: 오류 {len(errors)}개, 주의 {len(warns)}개 — 오류를 고친 뒤 다시 실행")
        sys.exit(1)
    print(f"결과: 통과 (주의 {len(warns)}개)" + (" — 주의 항목은 고치거나, 그대로 둔 이유를 보고에 적을 것" if warns else ""))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    d = sub.add_parser("draft")
    d.add_argument("post_dir")
    d.add_argument("--topic", required=True)
    d.add_argument("--title", required=True, help='"첫 줄|둘째 줄"')
    d.add_argument("--items", required=True, help="sources 아래 폴더 이름을 슬라이드 순서대로, 쉼표 구분")
    d.add_argument("--cover", help="표지 사진 (sources 기준 경로, 예: 05-michiko/g01.jpg)")
    d.add_argument("--preset", help="비우면 직전 게시물 다음 순서")
    d.add_argument("--force", action="store_true")
    d.set_defaults(fn=cmd_draft)
    c = sub.add_parser("check")
    c.add_argument("post_dir")
    c.set_defaults(fn=cmd_check)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
