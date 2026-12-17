"""edge-tts 로 mp3 + 단어 타임스탬프(JSON)를 만든다. shorts.py 가 `uv run --with edge-tts` 로 호출한다."""

import argparse
import asyncio
import json

import edge_tts


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", required=True)
    ap.add_argument("--rate", default="+0%")
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--words", required=True)
    a = ap.parse_args()

    comm = edge_tts.Communicate(a.text, a.voice, rate=a.rate, boundary="WordBoundary")
    words = []
    with open(a.out, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                words.append({"text": chunk["text"], "start": round(start, 3),
                              "end": round(start + chunk["duration"] / 1e7, 3)})
    with open(a.words, "w", encoding="utf-8") as f:
        json.dump({"words": words}, f, ensure_ascii=False)


asyncio.run(main())
