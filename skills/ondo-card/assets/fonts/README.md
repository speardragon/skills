# Bundled fonts

| File | Font | License |
|---|---|---|
| `PretendardVariable.woff2` | Pretendard (variable) | SIL OFL 1.1 — see `OFL-Pretendard.txt` |
| `Gelasio.ttf` | Gelasio (variable) | SIL OFL 1.1 — see `OFL-Gelasio.txt` |
| `Besley.ttf` | Besley (variable) | SIL OFL 1.1 — see `OFL-Besley.txt` |
| `CormorantGaramond.ttf` | Cormorant Garamond (variable) | SIL OFL 1.1 — see `OFL-CormorantGaramond.txt` |
| `GowunBatang-Regular.ttf` | Gowun Batang Regular | SIL OFL 1.1 — see `OFL-GowunBatang.txt` |
| `Outfit.ttf` | Outfit (variable) | SIL OFL 1.1 — see `OFL-Outfit.txt` |

All files are unmodified upstream builds. `scripts/render.py` loads them through `@font-face` when it renders slides. Georgia and Times New Roman are not bundled — the renderer uses the system copies and falls back to Gelasio.
