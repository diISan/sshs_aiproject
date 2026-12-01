"""supplementary/ 폴더를 dist/supplementary.zip으로 묶는다. 저장소 루트에서 실행한다.

  python scripts/make_supplementary_zip.py
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "supplementary"
DST = ROOT / "dist/supplementary.zip"


def main():
    DST.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in SRC.rglob("*") if p.is_file() and p.name != ".DS_Store")
    with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT))
    print(f"{len(files)}개 파일 → {DST.relative_to(ROOT)} ({DST.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
