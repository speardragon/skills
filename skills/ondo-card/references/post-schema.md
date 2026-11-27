# post.json 형식

작업 폴더의 `post.json` 하나가 게시물 전체를 정한다. 사진 경로는 작업 폴더 기준 상대 경로다.

```json
{
  "topic": "하프코트",
  "style": {"preset": "editorial"},
  "cover": {
    "file": "sources/02-tillber/g01.jpg",
    "focus": [0.5, 0.25],
    "crop": null,
    "scrim": "auto",
    "title": ["요즘 자꾸 눈길이 가는", "하프코트 모음"],
    "handle": "ondo_magazine"
  },
  "items": [
    {
      "brand": "TILLBER",
      "name": "울 하프 코트 · Butter",
      "price": 392000,
      "salePrice": null,
      "source": {"site": "29cm", "url": "https://product.29cm.co.kr/catalog/3588073", "checkedAt": "2026-11-26", "soldOut": false, "dir": "sources/02-tillber"},
      "layout": null,
      "photos": [
        {"file": "sources/02-tillber/g01.jpg", "focus": [0.5, 0.3]},
        {"file": "sources/02-tillber/g02.jpg"},
        {"file": "sources/02-tillber/g03.jpg", "fit": "contain"}
      ]
    }
  ],
  "caption": "⠀\n아침저녁으로 쌀쌀해진 요즘\n가볍게 입기 좋은 예쁜 하프코트를 모아봤어요🕵🏻‍♀️"
}
```

## style

보통은 `{"preset": "이름"}` 한 줄이면 된다. `post.py draft`가 채워 준다.

| 프리셋 | 서체 | 정렬 | 번호 |
|---|---|---|---|
| `classic` | georgia | 가운데 | 왼쪽 위 `01` |
| `editorial` | times | 왼쪽 | 없음 |
| `vintage` | slab (대문자) | 가운데 | 브랜드 위 `1` |
| `quiet` | georgia | 가운데 | 브랜드 위 `01` |
| `delicate` | garamond | 좌우 번갈아 | 브랜드 위 `1` |
| `soft` | times | 가운데 | 브랜드 위 `1` |

프리셋에 더해 쓸 수 있는 항목(필요할 때만):

| 항목 | 값 | 설명 |
|---|---|---|
| `showSale` | `true` | 할인가를 찍는다. 이게 없으면 `salePrice`가 있어도 정가만 찍힌다 |
| `sale` | `arrow` `percent` | 할인 표기 모양. `arrow`: ~~162,000~~ → 95,900 / `percent`: 정가 아래 줄에 19% → 176,850 |
| `price` | `plain` `krw` | `568,000` 또는 `KRW 568,000` |
| `accent` | 색상 코드 | 번호 색. 기본은 회색 |
| `seed` | 정수 | 배치 선택과 미세한 어긋남의 씨앗. 비우면 폴더 이름에서 정해져 다시 뽑아도 같다. 배치를 통째로 바꿔 보고 싶을 때만 넣는다 |

프리셋을 쓰지 않고 `brandFont`·`align`·`number`를 직접 적을 수도 있지만, 채널에 없던 조합이 되므로 점검에서 주의가 뜬다.

## cover

- `file`: 표지 사진
- `focus`: `[x, y]` 0~1. 사진이 세로로 잘릴 때 어디를 중심에 둘지. `[0.5, 0.3]`이면 가로 가운데, 세로는 위쪽 30% 지점
- `crop`: `[x0, y0, x1, y1]` 0~1. 원본의 일부만 쓸 때
- `zoom`: 1.0~1.3. 사진을 키워 `focus`로 옮길 여유를 만든다. 정사각형 원본은 세로 여유가 없어서, 제목 자리를 비우려면 `zoom`과 함께 `focus`의 y를 키운다(사진이 위로 올라간다)
- `scrim`: 아래쪽 어두운 그라데이션의 세기. `auto`(사진 밝기에 맞춤) 또는 0.3~0.7 사이 수
- `title`: 두 줄 배열. 길면 글자가 자동으로 줄어들지만 한 줄 13자 안쪽을 권장

## items[]

- `brand`, `name`, `price`: 화면에 찍히는 글자. `name`을 배열로 주면 줄을 나눈다
- `salePrice`: 할인가를 보여줄 때만. 다섯 상품 중 일부만 할인이어도 된다
- `source`: 화면에 찍히지 않는 기록. `dir`은 `shop.py product`로 받은 수집 폴더이고 반드시 있어야 한다 — 점검이 그 안의 `info.json`과 대조해 정가·품절·확인일을 검증한다. 정가를 수집하지 못한 상품은 사용자가 값을 직접 확인해 준 경우에만 `"priceConfirmedBy": "user"`를 적어 실을 수 있다
- `layout`: 비우면 자동. 지정하려면 `uv run "$SKILL_DIR/scripts/render.py" --layouts`에 나오는 이름
- `photos[]`: 첫 장이 큰 사진
  - `file`: 경로
  - `fit`: `cover`(기본, 칸에 맞춰 조금 잘림) / `contain`(잘리지 않음 — 제품 단독컷)
  - `focus`: 잘릴 때 중심점 `[x, y]`. 기본 `[0.5, 0.35]`
  - `crop`: 원본의 일부만 쓸 때 `[x0, y0, x1, y1]`

## 사진이 잘릴 때 손보는 순서

1. `focus`를 옮긴다 — 얼굴이 위에 있으면 y를 0.2 쪽으로
2. 배치를 바꾼다 — `layout`을 지정한다. 가로로 긴 사진은 `top-wide`, 세로로 긴 사진 셋은 `strips`가 잘 맞는다
3. `crop`으로 필요한 부분만 미리 잘라 비율을 맞춘다
4. 그래도 안 되면 그 사진을 뺀다
