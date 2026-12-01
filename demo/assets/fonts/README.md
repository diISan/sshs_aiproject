# 폰트

- Noto Sans KR 400·500·700 (Google Fonts, SIL Open Font License 1.1).
- 2026-12-01에 fonts.googleapis.com에서 TTF를 받아 `pyftsubset`으로 한글 음절 전체(U+AC00–D7A3), 한글 호환 자모, 라틴, 자주 쓰는 문장 부호만 남기고 woff2로 바꿨다. 발표장 노트북이 오프라인이어도 같은 글꼴로 보이게 하려고 저장소에 둔다.

```
pyftsubset NotoSansKR-<weight>.ttf --unicodes="U+0020-007E,U+00A0-00FF,U+00B7,U+2010-2027,U+2030-203A,U+2190-2193,U+2212,U+2264,U+2265,U+3000-303F,U+3131-318E,U+AC00-D7A3,U+FF01-FF5E" --layout-features='*' --flavor=woff2 --output-file=noto-sans-kr-<weight>.woff2
```
