#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""온도 매거진 카드 렌더러.

post.json → build/*.html → slides/NN.png (1080x1440) + preview.jpg

사용:
  uv run render.py <post-dir>            # 전체 렌더
  uv run render.py <post-dir> --only 2,4 # 일부만 — 파일 번호 기준 (1 = 표지 01.png, 2 = 첫 상품 02.png)
  uv run render.py --layouts             # 배치 이름 목록
  uv run render.py --history <posts-root> # 최근 게시물 스타일 요약
"""
from __future__ import annotations

import argparse
import html
import json
import random
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

W, H = 1080, 1440
SKILL = Path(__file__).resolve().parent.parent
FONTS = SKILL / "assets" / "fonts"
CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]

# 브랜드명 서체 계열 — 게시물당 하나만 사용
# family에 따옴표 금지 — style 속성(작은따옴표) 안에 그대로 들어감
BRAND_FONTS = {
    "georgia": {"family": "Georgia,Gelasio,Gowun Batang,serif", "size": 57, "num": 21, "weight": 400, "spacing": "0", "upper": False},
    "garamond": {"family": "Cormorant Garamond,Gowun Batang,serif", "size": 62, "num": 30, "weight": 500, "spacing": "0.01em", "upper": False},
    "slab": {"family": "Besley,Gowun Batang,serif", "size": 44, "num": 22, "weight": 400, "spacing": "0.07em", "upper": True},
    "times": {"family": "Times New Roman,Gelasio,Gowun Batang,serif", "size": 50, "num": 23, "weight": 400, "spacing": "0.01em", "upper": False},
}

# 채널에 실제로 있던 조합만 묶은 스타일 — 자유 조합보다 결과가 고르게 나옴
PRESETS = {
    "classic": {"brandFont": "georgia", "align": "center", "number": "corner", "numberFormat": "2d", "price": "plain", "paper": "#ffffff"},
    "quiet": {"brandFont": "georgia", "align": "center", "number": "above", "numberFormat": "2d", "price": "plain", "paper": "#ffffff"},
    "editorial": {"brandFont": "times", "align": "left", "number": "none", "numberFormat": "2d", "price": "plain", "paper": "#ffffff"},
    "vintage": {"brandFont": "slab", "align": "center", "number": "above", "numberFormat": "1", "price": "plain", "paper": "#fcfcfc"},
    "delicate": {"brandFont": "garamond", "align": "alt", "number": "above", "numberFormat": "1", "price": "plain", "paper": "#ffffff"},
    "soft": {"brandFont": "times", "align": "center", "number": "above", "numberFormat": "1", "price": "plain", "paper": "#ffffff"},
}
PRESET_ORDER = ["classic", "editorial", "vintage", "quiet", "delicate", "soft"]


def stable_seed(text: str) -> int:
    """폴더 이름에서 뽑는 고정 씨앗 — 같은 게시물은 언제 뽑아도 같은 배치."""
    return sum((i + 1) * b for i, b in enumerate(text.encode())) % 9973 + 1


def resolve_style(style: dict, slug: str) -> dict:
    """preset을 풀고 개별 항목으로 덮어씀. seed가 없으면 폴더 이름에서 만듦."""
    preset = style.get("preset")
    if preset and preset not in PRESETS:
        sys.exit(f"style.preset '{preset}' 없음 — 가능한 값: {', '.join(PRESETS)}")
    out = dict(PRESETS.get(preset, {}))
    out.update({k: v for k, v in style.items() if v is not None})
    out.setdefault("seed", stable_seed(slug))
    return out


def preset_of(style: dict) -> str | None:
    if style.get("preset") in PRESETS:
        return style["preset"]
    keys = ("brandFont", "align", "number")
    for name, p in PRESETS.items():
        if all(style.get(k) == p[k] for k in keys):
            return name
    return None


# 사진 영역(PA) 기준 정규화 좌표 [x, y, w, h]. 첫 칸이 큰 사진(hero).
LAYOUTS: dict[str, list[list[float]]] = {
    # 1장
    "single": [[0.14, 0.0, 0.72, 1.0]],
    # 2장
    "duo-step": [[0.0, 0.0, 0.63, 0.90], [0.68, 0.44, 0.32, 0.56]],
    "duo-step-r": [[0.37, 0.0, 0.63, 0.90], [0.0, 0.44, 0.32, 0.56]],
    "duo-overlap": [[0.08, 0.0, 0.62, 0.86], [0.56, 0.58, 0.34, 0.42]],
    "duo-overlap-r": [[0.30, 0.0, 0.62, 0.86], [0.10, 0.58, 0.34, 0.42]],
    "duo-side": [[0.0, 0.0, 0.48, 0.86], [0.52, 0.10, 0.48, 0.86]],
    # 3장
    "hero-left": [[0.0, 0.03, 0.60, 0.92], [0.64, 0.03, 0.36, 0.42], [0.64, 0.51, 0.36, 0.46]],
    "hero-right": [[0.40, 0.03, 0.60, 0.92], [0.0, 0.0, 0.36, 0.46], [0.0, 0.52, 0.36, 0.46]],
    "top-wide": [[0.02, 0.0, 0.96, 0.50], [0.0, 0.54, 0.47, 0.44], [0.52, 0.54, 0.47, 0.44]],
    "strips": [[0.345, 0.0, 0.31, 0.90], [0.0, 0.08, 0.31, 0.90], [0.69, 0.08, 0.31, 0.90]],
    "hero-left-low": [[0.02, 0.0, 0.58, 0.96], [0.68, 0.10, 0.29, 0.40], [0.68, 0.58, 0.29, 0.38]],
    # 4장
    "grid4": [[0.03, 0.0, 0.45, 0.47], [0.52, 0.03, 0.45, 0.47], [0.03, 0.51, 0.45, 0.47], [0.52, 0.54, 0.45, 0.44]],
    "top-one-three": [[0.22, 0.0, 0.56, 0.46], [0.0, 0.52, 0.31, 0.46], [0.345, 0.52, 0.31, 0.46], [0.69, 0.52, 0.31, 0.46]],
    "hero-left-col": [[0.0, 0.14, 0.60, 0.72], [0.68, 0.0, 0.28, 0.30], [0.68, 0.345, 0.28, 0.30], [0.68, 0.69, 0.28, 0.30]],
    "hero-right-col": [[0.40, 0.14, 0.60, 0.72], [0.04, 0.0, 0.28, 0.30], [0.04, 0.345, 0.28, 0.30], [0.04, 0.69, 0.28, 0.30]],
}
BY_COUNT = {
    1: ["single"],
    2: ["duo-step", "duo-step-r", "duo-overlap", "duo-overlap-r", "duo-side"],
    3: ["hero-left", "hero-right", "top-wide", "strips", "hero-left-low"],
    4: ["grid4", "top-one-three", "hero-left-col", "hero-right-col"],
}
# 겹치는 배치 — 두 번째 사진이 위로 올라옴
OVERLAP = {"duo-overlap", "duo-overlap-r"}


def grid_layout(n: int) -> list[list[float]]:
    cols = 3 if n > 4 else 2
    rows = (n + cols - 1) // cols
    gap = 0.03
    cw = (1 - gap * (cols - 1)) / cols
    rh = (1 - gap * (rows - 1)) / rows
    return [[(i % cols) * (cw + gap), (i // cols) * (rh + gap), cw, rh] for i in range(n)]


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    sys.exit("Chrome을 찾지 못함 — Google Chrome 설치 필요")


def font_css() -> str:
    def face(family: str, file: str, weight: str = "100 900") -> str:
        fmt = "woff2" if file.endswith("woff2") else "truetype"
        return (f"@font-face{{font-family:'{family}';src:url('{(FONTS / file).as_uri()}') format('{fmt}');"
                f"font-weight:{weight};font-display:block;}}")

    return "\n".join([
        face("Pretendard", "PretendardVariable.woff2", "45 920"),
        face("Gelasio", "Gelasio.ttf", "400 700"),
        face("Besley", "Besley.ttf", "400 900"),
        face("Cormorant Garamond", "CormorantGaramond.ttf", "300 700"),
        face("Gowun Batang", "GowunBatang-Regular.ttf", "400"),
        face("Outfit", "Outfit.ttf", "100 900"),
    ])


BASE_CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1440px;overflow:hidden}
body{position:relative;font-family:'Pretendard',sans-serif;-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}
.frame{position:absolute;overflow:hidden}
.frame img{width:100%;height:100%;display:block}
.txt{position:absolute;display:flex;flex-direction:column}
.brand{white-space:nowrap;line-height:1.14;color:#232323}
.name{font-size:29.5px;line-height:1.42;color:#4f4f4f;font-weight:400;letter-spacing:-0.005em;word-break:keep-all}
.price{font-size:27px;line-height:1.3;color:#5c5c5c;font-weight:400;letter-spacing:0.005em}
.price s{color:#9a9a9a;text-decoration-thickness:1px}
.price .sub{display:block;margin-top:5px;font-size:25px}
.num{color:#5c5c5c;font-weight:400}
.num,.brand{font-variant-numeric:lining-nums}
"""

FIT_JS = """
document.fonts.ready.then(()=>{
  for(const el of document.querySelectorAll('[data-fit]')){
    let s=parseFloat(getComputedStyle(el).fontSize);const min=+el.dataset.fit;
    while(el.scrollWidth>el.clientWidth+1&&s>min){s-=1;el.style.fontSize=s+'px';}
    if(el.scrollWidth>el.clientWidth+1){el.style.whiteSpace='normal';el.style.wordBreak='keep-all';el.dataset.wrapped='1';}
    el.dataset.final=String(s);
  }
});
"""


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def won(n: int | float) -> str:
    return f"{int(n):,}"


def price_html(item: dict, style: dict) -> str:
    fmt = style.get("price", "plain")
    price, sale = item.get("price"), item.get("salePrice")
    if price is None:
        return esc(item.get("priceText", ""))
    prefix = "KRW " if fmt == "krw" else ""
    # showSale을 켠 게시물에서만 할인가 표기 — salePrice가 섞여 들어가도 정가만 찍힘
    if style.get("showSale") and sale and sale < price:
        if style.get("sale", "arrow") == "percent":
            pct = round((1 - sale / price) * 100)
            return f"{prefix}{won(price)}<span class='sub'>{pct}% → {won(sale)}</span>"
        return f"<s>{prefix}{won(price)}</s> → {won(sale)}"
    return f"{prefix}{won(price)}"


def prepare_photo(post_dir: Path, build: Path, photo: dict, key: str) -> tuple[Path, float]:
    """crop 지정 시 잘라서 build에 저장. (경로, 가로/세로 비) 반환."""
    src = (post_dir / photo["file"]).resolve()
    if not src.exists():
        sys.exit(f"사진 없음: {src}")
    im = Image.open(src)
    crop = photo.get("crop")
    if crop:
        x0, y0, x1, y1 = crop
        box = (int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height))
        im = im.convert("RGB").crop(box)
        src = build / f"{key}.jpg"
        im.save(src, quality=95)
    return src, im.width / im.height


def place(slot: list[float], aspect: float, fit: str, pa: tuple[float, float, float, float], anchor: tuple[float, float]):
    """칸 안에서 사진 비율에 맞춰 틀 크기 조정.

    - contain: 사진 비율 그대로 (제품 단독컷 — 잘리면 안 됨)
    - cover: 칸 비율의 0.8~1.25배 범위에서 사진 비율 쪽으로 양보 (과한 크롭 방지)
    """
    px, py, pw, ph = pa
    sx, sy, sw, sh = px + slot[0] * pw, py + slot[1] * ph, slot[2] * pw, slot[3] * ph
    slot_aspect = sw / sh
    target = aspect if fit == "contain" else min(max(aspect, slot_aspect * 0.8), slot_aspect * 1.25)
    if target > slot_aspect:
        fw, fh = sw, sw / target
    else:
        fw, fh = sh * target, sh
    return sx + (sw - fw) * anchor[0], sy + (sh - fh) * anchor[1], fw, fh


def layout_score(slots: list[list[float]], shapes: list[tuple[float, str]], pa_aspect: float) -> float:
    """배치가 사진 비율과 얼마나 맞는지(0~1). 가장 손해 보는 사진 기준.

    - cover: 잘리고 남는 면적 비율
    - contain: 칸을 채우는 면적 비율
    """
    worst = 1.0
    for slot, (aspect, fit) in zip(slots, shapes):
        slot_aspect = slot[2] / slot[3] * pa_aspect
        if fit == "contain":
            # 칸보다 작게 들어갈 뿐 잘리지는 않으므로 감점을 완화
            kept = min(aspect / slot_aspect, slot_aspect / aspect) ** 0.5
        else:
            target = min(max(aspect, slot_aspect * 0.8), slot_aspect * 1.25)
            kept = min(target / aspect, aspect / target)
        worst = min(worst, kept)
    return worst


def family(name: str) -> str:
    return name.removesuffix("-r")


def pick_layout(shapes: list[tuple[float, str]], pa_aspect: float, rng: random.Random, used: list[str]) -> str:
    n = len(shapes)
    if n not in BY_COUNT:
        return f"grid{n}"
    names = BY_COUNT[n]
    # 제품 단독컷(contain)은 배경이 흰색이라 겹치면 큰 사진이 파인 것처럼 보임
    if any(fit == "contain" for _, fit in shapes):
        names = [x for x in names if x not in OVERLAP] or names
    scored = {name: layout_score(LAYOUTS[name], shapes, pa_aspect) for name in names}
    # 머리·제품이 잘리는 배치 제외 — 남는 면적 70% 미만이면 후보에서 뺌
    ok = [name for name, sc in scored.items() if sc >= 0.70]
    if not ok:
        ok = sorted(scored, key=scored.get, reverse=True)[:2]
    prev = used[-1] if used else None
    fresh = [x for x in ok if x != prev and family(x) != family(prev or "")] or [x for x in ok if x != prev] or ok
    # 게시물 안에서 덜 쓴 계열 우선 — 다섯 장의 리듬
    count = {x: sum(1 for u in used if family(u) == family(x)) for x in fresh}
    least = min(count.values())
    return rng.choice([x for x in fresh if count[x] == least])


def item_slide(post_dir: Path, build: Path, item: dict, idx: int, style: dict, used: list[str]) -> tuple[str, str, list[float]]:
    seed = int(style.get("seed", 1))
    rng = random.Random(seed * 1000 + idx)
    photos = item["photos"]
    prepared = [prepare_photo(post_dir, build, ph, f"s{idx + 1}p{i + 1}") for i, ph in enumerate(photos)]
    shapes = [(aspect, ph.get("fit", "cover")) for (_, aspect), ph in zip(prepared, photos)]
    pa_aspect = 936 / (985 - 168)
    layout = item.get("layout") or pick_layout(shapes, pa_aspect, rng, used)
    slots = LAYOUTS.get(layout) or grid_layout(len(photos))
    if len(slots) < len(photos):
        sys.exit(f"슬라이드 {idx + 2}: 배치 '{layout}'는 사진 {len(slots)}장용인데 {len(photos)}장 지정됨")
    score = layout_score(slots, shapes, pa_aspect)
    if score < 0.62:
        print(f"  주의: 슬라이드 {idx + 2} 배치 '{layout}'에서 사진이 {round((1 - score) * 100)}% 잘림 — 다른 배치나 crop 지정 검토")

    number = style.get("number", "corner")  # corner | above | none
    align = style.get("align", "center")  # center | left | alt
    if align == "alt":
        align = "left" if idx % 2 == 1 else "right"
    # 글자 블록 위치·간격 — 원본 실측값 (corner: 롱코트, above: 컵, none: 하프코트)
    text_top, gap_name, gap_price = {"corner": (1072, 27, 38), "above": (1079, 24, 20)}.get(number, (1090, 26, 30))
    pa_top = 168
    pa = (72.0, float(pa_top), 936.0, float(985 - pa_top))

    frames = []
    kept = []
    for i, photo in enumerate(photos):
        path, aspect = prepared[i]
        fit = photo.get("fit", "cover")
        slot = slots[i]
        # 바깥쪽 가장자리에 붙여 콜라주 윤곽 유지
        ax = 0.0 if slot[0] < 0.2 else (1.0 if slot[0] + slot[2] > 0.8 else 0.5)
        ay = 0.0 if slot[1] < 0.2 else (1.0 if slot[1] + slot[3] > 0.8 else 0.5)
        x, y, w, h = place(slot, aspect, fit, pa, (ax, ay))
        kept.append(1.0 if fit == "contain" else round(min((w / h) / aspect, aspect / (w / h)), 3))
        # 격자에서 살짝 어긋나게 — 손으로 놓은 느낌
        x += rng.uniform(-9, 9)
        y += rng.uniform(-9, 9)
        frames.append([x, y, w, h, path, photo, i])

    # 묶음 전체를 사진 영역 안에서 가운데 정렬
    x0 = min(f[0] for f in frames); x1 = max(f[0] + f[2] for f in frames)
    y0 = min(f[1] for f in frames); y1 = max(f[1] + f[3] for f in frames)
    dx = pa[0] + (pa[2] - (x1 - x0)) / 2 - x0
    dy = pa[1] + (pa[3] - (y1 - y0)) / 2 - y0
    left_edge, right_edge = x0 + dx, x1 + dx
    parts = []
    for x, y, w, h, path, photo, i in frames:
        fx, fy = photo.get("focus", [0.5, 0.35])
        fit = "contain" if photo.get("fit") == "contain" else "cover"
        z = 2 if (layout in OVERLAP and i == 1) else 1
        parts.append(
            f"<div class='frame' style='left:{x + dx:.1f}px;top:{y + dy:.1f}px;width:{w:.1f}px;height:{h:.1f}px;z-index:{z}'>"
            f"<img src='{path.as_uri()}' style='object-fit:{fit};object-position:{fx * 100:.1f}% {fy * 100:.1f}%'></div>")

    bf = BRAND_FONTS[style.get("brandFont", "georgia")]
    accent = style.get("accent")
    num_fmt = style.get("numberFormat", "2d")
    num_text = f"{idx + 1:02d}" if num_fmt == "2d" else str(idx + 1)
    num_color = accent or "#5c5c5c"
    ta = {"center": "center", "left": "flex-start", "right": "flex-end"}[align]
    brand = item["brand"].upper() if bf["upper"] else item["brand"]
    name = item["name"] if isinstance(item["name"], list) else [item["name"]]
    name_html = "<br>".join(esc(n) for n in name)

    # 왼쪽·오른쪽 정렬은 글자를 콜라주 가장자리에 맞춤
    if align == "left":
        box = f"left:{left_edge:.0f}px;width:{W - left_edge - 60:.0f}px"
    elif align == "right":
        box = f"left:60px;width:{right_edge - 60:.0f}px"
    else:
        box = "left:72px;width:936px"
    inner = ""
    if number == "above":
        inner += f"<div class='num' style='font-size:{bf['num']}px;line-height:1;margin-bottom:22px;color:{num_color};font-family:{bf['family']}'>{num_text}</div>"
    inner += (f"<div class='brand' data-fit='34' style='font-family:{bf['family']};font-size:{bf['size']}px;"
              f"font-weight:{bf['weight']};letter-spacing:{bf['spacing']};width:100%;text-align:{align}'>{esc(brand)}</div>")
    inner += f"<div class='name' style='margin-top:{gap_name}px;width:100%;text-align:{align}'>{name_html}</div>"
    inner += f"<div class='price' style='margin-top:{gap_price}px;width:100%;text-align:{align}'>{price_html(item, style)}</div>"
    body = "".join(parts)
    if number == "corner":
        body += f"<div class='num' style='position:absolute;left:72px;top:64px;font-size:25px;color:{num_color}'>{num_text}</div>"
    body += f"<div class='txt' style='top:{text_top}px;{box};align-items:{ta}'>{inner}</div>"
    page = (f"<!doctype html><html><head><meta charset='utf-8'><style>{font_css()}{BASE_CSS}"
            f"body{{background:{style.get('paper', '#ffffff')}}}</style></head><body>{body}<script>{FIT_JS}</script></body></html>")
    return page, layout, kept


def bottom_luma(path: Path, focus: list[float]) -> float:
    """표지로 잘렸을 때 아래 32% 영역의 평균 밝기(0~255)."""
    im = Image.open(path).convert("L")
    target = W / H
    if im.width / im.height > target:
        nw = int(im.height * target)
        x = int((im.width - nw) * focus[0])
        im = im.crop((x, 0, x + nw, im.height))
    else:
        nh = int(im.width / target)
        y = int((im.height - nh) * focus[1])
        im = im.crop((0, y, im.width, y + nh))
    im = im.resize((108, 144))
    px = im.crop((0, 98, 108, 144)).tobytes()
    return sum(px) / len(px)


def cover_slide(post_dir: Path, build: Path, cover: dict) -> str:
    path, _ = prepare_photo(post_dir, build, cover, "cover")
    fx, fy = cover.get("focus", [0.5, 0.3])
    # zoom > 1이면 사진을 키워 상하좌우로 옮길 여유를 만듦 — 정사각 원본은 zoom 없이는 세로 이동 불가
    zoom = min(max(float(cover.get("zoom", 1.0)), 1.0), 1.3)
    iw, ih = Image.open(path).size
    sc = max(W / iw, H / ih) * zoom
    dw, dh = iw * sc, ih * sc
    left, top = -(dw - W) * fx, -(dh - H) * fy
    scrim = cover.get("scrim", "auto")
    if scrim == "auto":
        luma = bottom_luma(path, [fx, fy])
        scrim = 0.62 if luma > 165 else (0.5 if luma > 110 else 0.36)
    scrim = float(scrim)
    lines = cover["title"] if isinstance(cover["title"], list) else str(cover["title"]).split("\n")
    title = "<br>".join(esc(t) for t in lines)
    handle = esc(cover.get("handle", "ondo_magazine"))
    css = f"""
    .bg{{position:absolute;inset:0;overflow:hidden}} .bg img{{position:absolute;left:{left:.1f}px;top:{top:.1f}px;width:{dw:.1f}px;height:{dh:.1f}px}}
    .scrim{{position:absolute;inset:0;background:linear-gradient(to bottom,rgba(0,0,0,0) 46%,rgba(0,0,0,{scrim * 0.42:.3f}) 66%,rgba(0,0,0,{scrim:.3f}) 100%)}}
    .title{{position:absolute;left:68px;right:60px;bottom:168px;color:#fff;font-weight:650;font-size:84px;line-height:1.2;letter-spacing:-0.012em;
      white-space:nowrap;text-shadow:0 2px 18px rgba(0,0,0,.22)}}
    .handle{{position:absolute;left:69px;bottom:104px;color:#fff;font-family:'Outfit','Pretendard',sans-serif;font-weight:500;font-size:27.5px;letter-spacing:0.005em;
      text-shadow:0 1px 10px rgba(0,0,0,.25)}}
    """
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{font_css()}{BASE_CSS}{css}</style></head><body>"
            f"<div class='bg'><img src='{path.as_uri()}'></div><div class='scrim'></div>"
            f"<div class='title' data-fit='58'>{title}</div><div class='handle'>{handle}</div>"
            f"<script>{FIT_JS}</script></body></html>")


def screenshot(chrome: str, html_path: Path, png_path: Path) -> None:
    cmd = [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
           f"--window-size={W},{H}", "--virtual-time-budget=6000", "--allow-file-access-from-files",
           "--default-background-color=ffffffff", f"--screenshot={png_path}", html_path.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if not png_path.exists():
        sys.exit(f"렌더 실패: {html_path.name}\n{r.stderr[-800:]}")
    im = Image.open(png_path)
    if im.size != (W, H):
        # 창 크기 옵션이 무시되는 환경 대비 — 정확히 1080x1440로 맞춤
        im.convert("RGB").crop((0, 0, min(W, im.width), min(H, im.height))).resize((W, H)).save(png_path)
        print(f"  주의: {png_path.name} 캡처 크기 {im.size} → {W}x{H}로 보정")


def fit_report(chrome: str, html_path: Path) -> dict:
    """글자 자동 축소 결과를 DOM에서 읽음 — 최종 크기와 줄바꿈 여부."""
    cmd = [chrome, "--headless=new", "--disable-gpu", "--virtual-time-budget=6000", "--allow-file-access-from-files",
           "--dump-dom", html_path.as_uri()]
    try:
        dom = subprocess.run(cmd, capture_output=True, text=True, timeout=90).stdout
    except subprocess.TimeoutExpired:
        return {}
    out = {}
    for m in re.finditer(r"<div class=\"(brand|title)\"([^>]*)>", dom):
        attrs = m.group(2)
        final = re.search(r"data-final=\"([\d.]+)\"", attrs)
        out[m.group(1)] = {"fontSize": float(final.group(1)) if final else None, "wrapped": "data-wrapped" in attrs}
    return out


def preview(slides: list[Path], out: Path) -> None:
    cols = 3
    tw, th = 540, 720
    rows = (len(slides) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 12, rows * th + (rows + 1) * 12), "#d9d9d9")
    for i, p in enumerate(slides):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (12 + (i % cols) * (tw + 12), 12 + (i // cols) * (th + 12)))
    sheet.save(out, quality=90)


def history(root: Path) -> None:
    posts = sorted(root.glob("*/post.json"), reverse=True)[:6]
    if not posts:
        print("이전 게시물 없음")
        return
    for p in posts:
        d = json.loads(p.read_text())
        s = resolve_style(d.get("style", {}), p.parent.name)
        brands = ", ".join(i["brand"] for i in d.get("items", []))
        print(f"{p.parent.name}: preset={preset_of(s) or '직접 조합'} (font={s.get('brandFont')} align={s.get('align')} "
              f"number={s.get('number')}) | {d.get('topic', '')} | {brands}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("post_dir", nargs="?")
    ap.add_argument("--only", help="다시 뽑을 파일 번호, 쉼표 구분 — 1 = 표지(01.png), 2 = 첫 상품(02.png)")
    ap.add_argument("--layouts", action="store_true")
    ap.add_argument("--history", metavar="POSTS_ROOT")
    a = ap.parse_args()
    if a.layouts:
        for n, names in BY_COUNT.items():
            print(f"사진 {n}장: {', '.join(names)}")
        print("사진 5장 이상: 자동 격자")
        print("스타일 프리셋:", ", ".join(PRESET_ORDER))
        return
    if a.history:
        history(Path(a.history))
        return
    if not a.post_dir:
        ap.error("post_dir 필요")

    post_dir = Path(a.post_dir).resolve()
    post = json.loads((post_dir / "post.json").read_text())
    style = resolve_style(post.get("style", {}), post_dir.name)
    build = post_dir / "build"
    slides_dir = post_dir / "slides"
    build.mkdir(exist_ok=True)
    slides_dir.mkdir(exist_ok=True)
    only = {int(x) for x in a.only.split(",")} if a.only else None
    chrome = find_chrome()

    pages: list[tuple[int, str]] = [(1, cover_slide(post_dir, build, post["cover"]))]
    report: dict = {"style": style, "slides": {"01": {"kind": "cover"}}}
    used: list[str] = []
    for idx, item in enumerate(post["items"]):
        page, layout, kept = item_slide(post_dir, build, item, idx, style, used)
        used.append(layout)
        print(f"  {idx + 2:02d}.png: {item['brand']} — 배치 {layout}, 사진 {len(item['photos'])}장")
        pages.append((idx + 2, page))
        report["slides"][f"{idx + 2:02d}"] = {"kind": "item", "layout": layout, "kept": kept}

    if only:
        missing = only - {n for n, _ in pages}
        if missing:
            sys.exit(f"--only 번호 오류: {sorted(missing)} — 파일 번호 기준 (1 = 표지 01.png, 2 = 첫 상품 02.png … {len(pages)})")
        print("  다시 뽑는 파일:", ", ".join(f"{n:02d}.png" for n in sorted(only)))
    for n, page in pages:
        hp = build / f"slide-{n:02d}.html"
        png = slides_dir / f"{n:02d}.png"
        if only and n not in only:
            # 요청하지 않은 슬라이드 — 내용이 그대로면 유지, post.json 수정으로 바뀌었으면 함께 다시 뽑음
            if png.exists() and hp.exists() and hp.read_text() == page:
                png.touch()
                continue
            print(f"  {n:02d}.png도 내용이 바뀌어 함께 다시 뽑음")
        hp.write_text(page)
        screenshot(chrome, hp, slides_dir / f"{n:02d}.png")
        report["slides"][f"{n:02d}"]["text"] = fit_report(chrome, hp)
    # 상품 수가 줄었을 때 이전 렌더의 남는 번호 제거 — 미리보기·업로드에 섞이지 않게
    for stale in slides_dir.glob("[0-9][0-9].png"):
        if int(stale.stem) > len(pages):
            stale.unlink()
    slides = sorted(slides_dir.glob("[0-9][0-9].png"))
    preview(slides, post_dir / "preview.jpg")
    if only and (build / "report.json").exists():
        # 일부만 다시 뽑았을 때 나머지 슬라이드의 글자 기록 유지
        old = json.loads((build / "report.json").read_text()).get("slides", {})
        for k, v in report["slides"].items():
            if "text" not in v and "text" in old.get(k, {}):
                v["text"] = old[k]["text"]
    (build / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    if post.get("caption"):
        (post_dir / "caption.txt").write_text(post["caption"].rstrip() + "\n")
    print(f"완료: {slides_dir} ({len(slides)}장), 미리보기 {post_dir / 'preview.jpg'}")


if __name__ == "__main__":
    main()
