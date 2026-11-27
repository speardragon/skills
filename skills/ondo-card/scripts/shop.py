#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""29CM · 무신사 · 이케아 상품 검색과 사진 수집 (Aside 브라우저 경유).

사용:
  uv run shop.py search 29cm "파사드패턴 캐시미어 코트" [--page 2] [--sheet results.jpg]
  uv run shop.py search musinsa "무신사 스탠다드 체스터 코트"
  uv run shop.py search ikea "테이블 조명"
  uv run shop.py product <상품 URL> --out <post-dir>/sources/01-brand [--detail]
  uv run shop.py cuts <긴 상세 이미지> --out <dir>      # 상세 이미지를 컷 단위로 분리
  uv run shop.py sheet <dir> [--out candidates.jpg]     # 후보 사진 모아보기

검색·상품 페이지는 반드시 브라우저로 연다 — 세 사이트 모두 브라우저가 아닌 요청을 거부하거나
결과를 스크립트로 그리기 때문. 이미지 파일만 직접 내려받는다.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

from PIL import Image, ImageDraw

MARK = "@@ONDO@@"

SEARCH_URL = {
    "29cm": "https://www.29cm.co.kr/store/search?keyword={q}&sort=RECOMMENDED&page={page}",
    "musinsa": "https://www.musinsa.com/search/goods?keyword={q}&page={page}",
    "ikea": "https://www.ikea.com/kr/ko/search/?q={q}",
}

# 페이지 안에서 실행되는 추출 함수. ready = 결과가 다 그려졌는지(0건 확정 포함)
EXTRACT = {
    "29cm": r"""() => {
      const m = document.body.innerText.match(/총\s*([\d,]+)\s*개 상품/);
      const by = new Map();
      for (const a of document.querySelectorAll('a[href*="product.29cm.co.kr/catalog/"]')) {
        const id = a.href.match(/catalog\/(\d+)/)[1];
        let c = by.get(id);
        if (!c) { const li = a.closest('li'); c = { id, url: 'https://product.29cm.co.kr/catalog/' + id, text: li ? li.innerText.replace(/\n+/g, ' | ') : '', thumb: null }; by.set(id, c); }
        const im = a.querySelector('img'); if (im && !c.thumb) c.thumb = im.src;
      }
      const total = m ? +m[1].replace(/,/g, '') : null;
      return { ready: m !== null && (by.size > 0 || total === 0), total, items: [...by.values()] };
    }""",
    "musinsa": r"""() => {
      const m = document.title.match(/총\s*([\d,]+)건/);
      const by = new Map();
      for (const a of document.querySelectorAll('a[href*="/products/"]')) {
        const mm = a.href.match(/products\/(\d+)/); if (!mm) continue;
        const id = mm[1];
        let c = by.get(id);
        if (!c) { c = { id, url: 'https://www.musinsa.com/products/' + id, text: '', thumb: null }; by.set(id, c); }
        // 카드 범위 — 다른 상품 링크가 섞이기 직전까지만 올라감 (더 올라가면 첫 상품 사진을 집음)
        const others = (el) => new Set([...el.querySelectorAll('a[href*="/products/"]')].map((x) => (x.href.match(/products\/(\d+)/) || [])[1]).filter(Boolean)).size;
        let box = a; for (let i = 0; i < 8 && box.parentElement && others(box.parentElement) <= 1; i++) box = box.parentElement;
        const t = box.innerText.replace(/\n+/g, ' | ');
        if (t.length > c.text.length && t.length < 400) c.text = t;
        const im = box.querySelector('img'); if (im && !c.thumb) c.thumb = im.src;
      }
      const total = m ? +m[1].replace(/,/g, '') : null;
      return { ready: m !== null && (by.size > 0 || total === 0), total, items: [...by.values()] };
    }""",
    "ikea": r"""() => {
      const by = new Map();
      for (const a of document.querySelectorAll('a[href*="/kr/ko/p/"]')) {
        const url = a.href.split('?')[0].split('#')[0];
        let c = by.get(url);
        if (!c) { c = { id: (url.match(/-(s?\d+)\/?$/) || [])[1] || url, url, text: '', thumb: null }; by.set(url, c); }
        const others = (el) => new Set([...el.querySelectorAll('a[href*="/kr/ko/p/"]')].map((x) => x.href.split('?')[0].split('#')[0])).size;
        let box = a; for (let i = 0; i < 8 && box.parentElement && others(box.parentElement) <= 1; i++) box = box.parentElement;
        const t = box.innerText.replace(/\n+/g, ' | ');
        if (t.length > c.text.length && t.length < 400) c.text = t;
        const im = box.querySelector('img'); if (im && !c.thumb) c.thumb = im.src;
      }
      const none = /검색 결과가 없|찾을 수 없|결과 0/.test(document.body.innerText);
      return { ready: by.size > 0 || none, total: by.size, items: [...by.values()] };
    }""",
}

PRODUCT_EXTRACT = r"""() => {
  const products = [];
  for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      const j = JSON.parse(s.textContent);
      const arr = j['@graph'] || (Array.isArray(j) ? j : [j]);
      for (const x of arr) if (x && x['@type'] === 'Product') products.push(x);
    } catch (e) {}
  }
  const meta = (k) => document.querySelector(`meta[property="${k}"],meta[name="${k}"]`)?.content || null;
  const detail = [...document.querySelectorAll('img')]
    .filter((i) => i.naturalWidth >= 600 && i.naturalHeight >= 900 && i.getBoundingClientRect().width >= 500)
    .map((i) => ({ src: i.currentSrc || i.src, w: i.naturalWidth, h: i.naturalHeight }));
  return {
    title: document.title, url: location.href, product: products[0] || null,
    meta: { normal: meta('product:price:normal_price'), amount: meta('product:price:amount'), availability: meta('product:availability'), brand: meta('product:brand') },
    text: document.body.innerText.slice(0, 5000), detail,
  };
}"""


def run_aside(js: str, timeout: int = 150) -> dict:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(js)
        path = f.name
    try:
        r = subprocess.run(["aside", "repl", "--file", path], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        sys.exit("aside CLI 없음 — Aside 브라우저 설치 필요 (aside-browser 스킬 참고)")
    for line in (r.stdout + "\n" + r.stderr).splitlines():
        if line.startswith(MARK):
            return json.loads(line[len(MARK):])
    sys.exit("브라우저 응답을 읽지 못함:\n" + (r.stdout + r.stderr)[-1500:])


def cmd_search(a: argparse.Namespace) -> None:
    url = SEARCH_URL[a.site].format(q=urllib.parse.quote(a.keyword), page=a.page)
    js = f"""
const p1 = await openTab({json.dumps(url)});
let out = null;
// 고정 대기 금지 — 0건 확정과 아직 안 뜬 상태를 구분하려고 ready까지 폴링
for (let i = 0; i < 24; i++) {{
  await sleep(500);
  out = await p1.evaluate({EXTRACT[a.site]});
  if (out.ready) break;
}}
console.log({json.dumps(MARK)} + JSON.stringify(out));
"""
    out = run_aside(js)
    items = out["items"][: a.limit]
    status = "확정" if out["ready"] else "미확정(로딩 지연 — 다시 시도)"
    print(f"[{a.site}] '{a.keyword}' 총 {out['total']}건 ({status}), {len(items)}개 표시")
    if out["ready"] and not items:
        print("  → 0건은 '없음'이 아닐 수 있음. 검색어를 2~3단어로 줄이거나(문장형·긴 검색어는 0건이 나옴) 브랜드 표기를 한글↔영문으로 바꿔 다시 검색")
    elif items:
        print("  줄 형식: 브랜드 | 상품명 | (할인율) | 지금 판매가 | 배지·후기 … — 정가와 품절은 product 명령에서 확인")
    for i, it in enumerate(items, 1):
        print(f"{i:>2}. {it['url']}\n    {it['text'][:210]}")
    if a.sheet:
        print("대표 사진 모아보기:", thumbs_sheet(items, Path(a.sheet)))
    if a.json:
        Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1))


def upgrade_image_url(url: str) -> list[str]:
    """큰 해상도 주소 후보를 앞에, 원래 주소를 마지막에."""
    cands = []
    if "msscdn.net" in url and "/thumbnails/" not in url:
        big = re.sub(r"_(\d+)\.(jpg|jpeg|png)$", r"_big.\2", url).replace("msscdn.net/images/", "msscdn.net/thumbnails/images/")
        cands.append(big + "?w=1200")
    if "ikea.com" in url and "?" not in url:
        cands.append(url + "?f=xl")
    if "img.29cm.co.kr" in url and "?" not in url:
        cands.append(url + "?width=1440")
    cands.append(url)
    return cands


def download(url: str, dest: Path) -> bool:
    for cand in upgrade_image_url(url):
        subprocess.run(["curl", "-sS", "-L", "-m", "60", "-o", str(dest), cand], capture_output=True)
        try:
            with Image.open(dest) as im:
                im.verify()
            return True
        except Exception:
            dest.unlink(missing_ok=True)
    return False


def parse_product(raw: dict) -> dict:
    p = raw.get("product") or {}
    title = raw.get("title", "")
    # 29CM·무신사 제목 형식: 한글브랜드(ENGLISH) 상품명 - ...
    m = re.match(r"^(.+?)\(([^)]+)\)\s+(.+?)\s+-\s", title)
    brand_ko = (p.get("brand") or {}).get("name") if isinstance(p.get("brand"), dict) else p.get("brand")
    brand_en = m.group(2) if m else None
    offers = p.get("offers") or {}
    if isinstance(offers, list):
        offers = offers[0] if offers else {}
    meta = raw.get("meta", {})
    list_price = meta.get("normal") or offers.get("price") or offers.get("lowPrice")
    list_price = int(float(list_price)) if list_price else None
    sale = None
    text, name = raw.get("text", ""), p.get("name") or ""
    url = raw.get("url") or ""
    series = None
    if "29cm.co.kr" in url:
        # 29CM 구조화 데이터의 price는 브랜드 할인이 반영된 판매가 — 정가로 쓰면 틀림. 정가는 본문에서만 읽음
        # 본문 형식: 상품명 … "26,000원" [ "34%" "17,290원" ] (정가, 총 할인율, 쿠폰 적용가)
        list_price = None
        if name and name in text:
            after = text[text.index(name) + len(name):][:400]
            mm = re.search(r"([\d,]{4,})원(?:\s*(\d+)%\s*([\d,]{4,})원)?", after)
            if mm:
                list_price = int(mm.group(1).replace(",", ""))
                sale = int(mm.group(3).replace(",", "")) if mm.group(3) else None
    elif meta.get("amount") and list_price and int(float(meta["amount"])) < list_price:
        sale = int(float(meta["amount"]))
    if "ikea.com" in url and name:
        # 이케아 상품명: "LAMPAN 람판 LED이동식조명 - …" — 브랜드 줄에는 시리즈명을 씀
        ms = re.match(r"^([A-ZÅÄÖÆØÉ0-9][A-ZÅÄÖÆØÉ0-9 /&-]*?)\s+[가-힣]", name)
        series = ms.group(1).strip() if ms else None
    avail = f"{offers.get('availability', '')} {meta.get('availability') or ''}"
    images = []
    for im in p.get("image") or []:
        u = im.get("contentUrl") or im.get("url") if isinstance(im, dict) else im
        if u and u not in images:
            images.append(u)
    return {
        "url": url, "title": title, "brandKo": brand_ko or meta.get("brand"), "brandEn": brand_en, "series": series,
        "name": p.get("name") or (m.group(3) if m else None), "listPrice": list_price, "salePrice": sale,
        "soldOut": bool(re.search(r"OutOfStock|SoldOut|재고없음|품절", avail)), "images": images,
        "checkedAt": datetime.date.today().isoformat(),
    }


def cmd_product(a: argparse.Namespace) -> None:
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    scroll = "for (let i = 0; i < 14; i++) { await p1.mouse.wheel(0, 3000); await sleep(300); }" if a.detail else ""
    js = f"""
const p1 = await openTab({json.dumps(a.url)});
let out = null;
for (let i = 0; i < 20; i++) {{
  await sleep(500);
  out = await p1.evaluate({PRODUCT_EXTRACT});
  if (out.product) break;
}}
{scroll}
if ({'true' if a.detail else 'false'}) out = await p1.evaluate({PRODUCT_EXTRACT});
console.log({json.dumps(MARK)} + JSON.stringify(out));
"""
    raw = run_aside(js)
    info = parse_product(raw)
    # 사이트가 주소를 바꿔 보내도(29CM catalog → products) 요청한 주소를 기록
    info["finalUrl"], info["url"] = info["url"], a.url
    files = []
    for i, u in enumerate(info["images"][: a.max], 1):
        dest = out_dir / f"g{i:02d}.jpg"
        if download(u, dest):
            files.append(dest.name)
    if a.detail:
        gallery = {u.split("?")[0] for u in info["images"]}
        strips = [d for d in raw.get("detail", []) if d["src"].split("?")[0] not in gallery and d["h"] >= 1200][:6]
        if not strips:
            print("  상세 이미지 없음 — 이 상품은 상세 페이지에 긴 이미지가 없거나 읽히지 않음. 대표 이미지만으로 판단")
        for i, d in enumerate(strips, 1):
            dest = out_dir / f"detail{i:02d}.jpg"
            if download(d["src"], dest):
                n = split_cuts(dest, out_dir, f"d{i:02d}")
                print(f"  상세 이미지 {dest.name} ({d['w']}x{d['h']}) → {n}조각 (여백 기준으로 나눈 것 — 글자 든 배너도 섞임, 눈으로 거를 것)")
    info["files"] = files
    (out_dir / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    sheet = make_sheet(out_dir, out_dir / "candidates.jpg")
    sale = f" (참고: 지금 판매가 {info['salePrice']:,} — 카드에는 정가만 싣는다)" if info["salePrice"] else ""
    price = f"{info['listPrice']:,}" if info["listPrice"] else "읽지 못함"
    print(f"{info['brandEn'] or info['brandKo']} / {info['name']}")
    if info.get("series"):
        print(f"  시리즈: {info['series']} (이케아는 카드의 브랜드 줄에 시리즈명이 들어간다)")
    print(f"  정가 {price} · {'품절' if info['soldOut'] else '판매중'} · 확인일 {info['checkedAt']}{sale}")
    print(f"  대표 이미지 {len(files)}장 저장: {out_dir}")
    print(f"  후보 모아보기: {sheet}")
    if not info["listPrice"]:
        print("  주의: 정가를 읽지 못함 — 추측하지 말고 브라우저로 상품 페이지를 직접 확인할 것")


def split_cuts(path: Path, out_dir: Path, prefix: str) -> int:
    """세로로 긴 상세 이미지를 단색 여백 기준으로 컷 분리."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    small = im.resize((64, h)).convert("L")
    px = small.load()
    flat = []
    for y in range(h):
        row = [px[x, y] for x in range(64)]
        flat.append(max(row) - min(row) < 10)
    cuts, start = [], None
    run = 0
    for y in range(h):
        if flat[y]:
            run += 1
            if start is not None and run >= 10:
                cuts.append((start, y - run + 1))
                start = None
        else:
            if start is None:
                start = y
            run = 0
    if start is not None:
        cuts.append((start, h))
    n = 0
    for y0, y1 in cuts:
        if y1 - y0 < 320:
            continue
        seg = im.crop((0, y0, w, y1))
        # 좌우 단색 여백 제거
        col = seg.resize((w, 32)).convert("L").load()
        xs = [x for x in range(w) if max(col[x, yy] for yy in range(32)) - min(col[x, yy] for yy in range(32)) >= 10]
        if not xs or xs[-1] - xs[0] < 280:
            continue
        seg = seg.crop((xs[0], 0, xs[-1] + 1, seg.height))
        n += 1
        seg.save(out_dir / f"{prefix}-{n:02d}.jpg", quality=94)
    return n


def make_sheet(src_dir: Path, out: Path) -> Path:
    files = sorted(p for p in src_dir.glob("*.jpg") if p.name != out.name and not p.name.startswith(("detail", "candidates")))
    if not files:
        return out
    tw, th, pad, label = 300, 380, 10, 28
    cols = min(6, len(files))
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + label + pad) + pad), "white")
    draw = ImageDraw.Draw(sheet)
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGB")
        size = im.size
        im.thumbnail((tw, th))
        x = pad + (i % cols) * (tw + pad)
        y = pad + (i // cols) * (th + label + pad)
        sheet.paste(im, (x + (tw - im.width) // 2, y + label))
        draw.text((x + 2, y + 6), f"{f.name}  {size[0]}x{size[1]}", fill="#222222")
    sheet.save(out, quality=88)
    return out


def thumbs_sheet(items: list[dict], out: Path) -> Path:
    """검색 결과의 대표 사진을 번호와 함께 한 장으로 — 상품 페이지를 열기 전에 사진 결을 거름."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tw, th, pad, label = 240, 300, 8, 22
    cols = min(6, max(1, len(items)))
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + label + pad) + pad), "white")
    draw = ImageDraw.Draw(sheet)
    with tempfile.TemporaryDirectory() as tmp:
        for i, it in enumerate(items):
            x = pad + (i % cols) * (tw + pad)
            y = pad + (i // cols) * (th + label + pad)
            draw.text((x + 2, y + 4), f"{i + 1}", fill="#222222")
            dest = Path(tmp) / f"{i}.img"
            if not it.get("thumb"):
                continue
            subprocess.run(["curl", "-sS", "-L", "-m", "30", "-o", str(dest), it["thumb"]], capture_output=True)
            try:
                im = Image.open(dest).convert("RGB")
            except Exception:
                continue
            im.thumbnail((tw, th))
            sheet.paste(im, (x + (tw - im.width) // 2, y + label))
    sheet.save(out, quality=86)
    return out


def cmd_cuts(a: argparse.Namespace) -> None:
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    src = Path(a.image)
    print(f"컷 {split_cuts(src, out_dir, src.stem)}장 → {out_dir}")


def cmd_sheet(a: argparse.Namespace) -> None:
    d = Path(a.dir)
    print(make_sheet(d, Path(a.out) if a.out else d / "candidates.jpg"))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("site", choices=list(SEARCH_URL))
    s.add_argument("keyword")
    s.add_argument("--page", type=int, default=1)
    s.add_argument("--limit", type=int, default=12)
    s.add_argument("--json")
    s.add_argument("--sheet", help="검색 결과 대표 사진 모아보기를 저장할 경로")
    s.set_defaults(fn=cmd_search)
    p = sub.add_parser("product")
    p.add_argument("url")
    p.add_argument("--out", required=True)
    p.add_argument("--detail", action="store_true", help="상세 이미지도 받아 컷 분리")
    p.add_argument("--max", type=int, default=10)
    p.set_defaults(fn=cmd_product)
    c = sub.add_parser("cuts")
    c.add_argument("image")
    c.add_argument("--out", required=True)
    c.set_defaults(fn=cmd_cuts)
    sh = sub.add_parser("sheet")
    sh.add_argument("dir")
    sh.add_argument("--out")
    sh.set_defaults(fn=cmd_sheet)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
