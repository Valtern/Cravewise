# Catalog glyph fallback

`CraveWiseCatalog.otf` contains the **493 non-ASCII characters** in the reviewed
ingredient presentation artifact (232,892 bytes). It fixes missing CJK/Hangul
glyphs observed in the Flutter web preview without downloading fonts at runtime.
Latin UI typography remains unchanged. This is finite catalog coverage, not a
complete multilingual keyboard font; newly admitted names need a rebuilt subset.

Upstream: [Noto Sans CJK](https://github.com/notofonts/noto-cjk), commit
`f8d157532fbfaeda587e826d4cd5b21a49186f7c`,
`Sans/OTF/TraditionalChinese/NotoSansCJKtc-Regular.otf`.
The full upstream font supports Chinese, Japanese and Korean; its Traditional
Chinese default glyph shapes are used here. The subset is renamed
`CraveWiseCatalog`; the SIL Open Font License and upstream notices are in
`OFL.txt` and retained in its name table.

Source SHA-256: `dce08bd4fd91aa8aa76ed8fea4b694c2dfb8550f67871e326843212ddbeb88b4`.
Subset SHA-256: `da2b8fd703fbf2102bf83a7686506b7669cd18a3302de0a90be9973fb1fca85d`.

With FontTools **4.60.1** installed in a separate tooling environment, rebuild
from the repository root (no network calls in the script):

```powershell
python backend/research/ingredient_experience/build_font.py <upstream-font.otf> .
```

Inspect native search results after rebuilding and update these hashes/counts.
Do not commit the 16 MB source font or the tooling environment. Rebuilding from
the recorded source and presentation artifact must reproduce the subset bytes.
