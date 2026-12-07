#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["unhwp==0.24.2"]
# ///
"""HWP/HWPX → Markdown 변환. 결과 .md와 그림 폴더를 out_dir에 쓰고 요약을 stdout에 출력.

사용: uv run --script hwp2md.py <입력.hwp|.hwpx> [--out DIR] [--html-tables] [--cleanup] [--no-images]
"""
import argparse
import re
import sys
from pathlib import Path

import unhwp

FORMAT_NAMES = {
    unhwp.FORMAT_HWP5: "HWP 5.x",
    unhwp.FORMAT_HWPX: "HWPX",
    unhwp.FORMAT_HWP3: "HWP 3.x",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("--out", type=Path, help="출력 폴더 (기본: 입력 파일과 같은 폴더)")
    ap.add_argument("--html-tables", action="store_true",
                    help="병합 셀 표를 rowspan/colspan HTML로 — 숫자 표 대조용")
    # 기본 끔 — 0.24.2 standard 정리가 가운뎃점(·)을 "- "로 바꾸고 표 앞 빈 줄을 지워 내용이 변함
    ap.add_argument("--cleanup", action="store_true", help="쪽번호·반복 머리말 제거 (긴 보고서용, 내용 변형 주의)")
    ap.add_argument("--no-images", action="store_true", help="그림 파일 저장 생략")
    args = ap.parse_args()

    src = args.src.expanduser().resolve()
    if not src.is_file():
        print(f"ERROR: 파일 없음 — {src}", file=sys.stderr)
        return 2

    fmt = unhwp.detect_format(str(src))
    if fmt == unhwp.FORMAT_UNKNOWN:
        print(f"ERROR: HWP/HWPX가 아님 — {src.name} (PDF·docx면 Read로 직접 읽기)", file=sys.stderr)
        return 3

    out_dir = (args.out.expanduser().resolve() if args.out else src.parent)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src.stem
    assets_name = f"{stem}_assets"

    opts = unhwp.RenderOptions(
        image_path_prefix=f"{assets_name}/",
        table_fallback="html" if args.html_tables else "markdown",
        cleanup=unhwp.CleanupOptions() if args.cleanup else None,
    )

    try:
        with unhwp.parse(str(src), render_options=opts) as result:
            md = result.markdown
            saved = []
            if not args.no_images and result.image_count:
                assets = out_dir / assets_name
                assets.mkdir(exist_ok=True)
                for img in result.images:
                    img.save(str(assets / img.name))
                    saved.append(img.name)
    except unhwp.UnhwpError as e:
        print(f"ERROR: 변환 실패 — {e} (손상·배포용·암호 문서일 수 있음 → PDF 요청)", file=sys.stderr)
        return 4

    md_path = out_dir / f"{stem}.md"
    md_path.write_text(md, encoding="utf-8")

    md_tables = len(re.findall(r"^\|\s*:?-+", md, flags=re.M))
    html_tables = md.count("<table")
    print(f"format: {FORMAT_NAMES.get(fmt, fmt)}")
    print(f"markdown: {md_path}")
    print(f"size: {len(md)} chars, {md.count(chr(10)) + 1} lines")
    print(f"tables: {md_tables + html_tables}")
    print(f"images: {len(saved)} saved" + (f" → {out_dir / assets_name}" if saved else ""))
    if len(md.strip()) < 50:
        print("WARN: 본문이 거의 비어 있음 — 이미지 스캔본이거나 배포용(암호) 문서일 수 있음")
    return 0


if __name__ == "__main__":
    sys.exit(main())
