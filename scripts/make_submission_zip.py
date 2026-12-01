"""클래스룸 제출용 프로젝트 파일 zip(코드, 노트북, 문서, 결과, 데모, 가공 데이터)을 dist/에 만든다.

  python scripts/make_submission_zip.py
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DST = ROOT / "dist/2612윤이산_2711이찬율_프로젝트파일.zip"

# 담을 경로이며, 원본 데이터(data/raw)와 작업용 기록(CLAUDE.md, docs/HANDOFF.md, 개발로그, 계획서, 디자인 도구 설정)은 뺀다.
INCLUDE = ["README.md", "requirements.txt", "scripts", "notebooks", "demo", "results", "supplementary", "archive",
           "data/README.md", "data/processed", "data/example",
           "docs/features.md", "docs/model_a.md", "docs/model_b.md", "docs/simulator.md", "docs/role_model.md", "docs/demo.md",
           "docs/survey", "docs/final"]
SKIP_PARTS = {"__pycache__", ".DS_Store", "_cache", ".ipynb_checkpoints"}


def files():
    """INCLUDE 아래의 파일을 모으되 캐시와 임시 파일은 뺀다."""
    for item in INCLUDE:
        p = ROOT / item
        paths = [p] if p.is_file() else sorted(q for q in p.rglob("*") if q.is_file())
        for q in paths:
            if not SKIP_PARTS & set(q.relative_to(ROOT).parts):
                yield q


def main():
    """파일을 저장소 기준 경로로 zip에 담는다."""
    DST.parent.mkdir(parents=True, exist_ok=True)
    fs = list(files())
    with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED) as z:
        for q in fs:
            z.write(q, Path("sshs_aiproject") / q.relative_to(ROOT))
    print(f"{len(fs)}개 파일 → {DST.relative_to(ROOT)} ({DST.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
