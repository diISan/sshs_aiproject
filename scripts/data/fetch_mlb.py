"""MLB 데이터를 retrosheet.org와 SABR(Lahman)에서 내려받아 data/raw/pro/mlb 아래에 푼다.

수집 방법은 파일 다운로드다. 계획서에서 쓰는 표만 압축을 푼다.
  Retrosheet 시즌별 CSV   https://www.retrosheet.org/downloads/{연도}/{연도}csvs.zip
                          plays(플레이 전후 주자·아웃, 진루 규칙 추정), gameinfo(경기 유형으로 정규시즌 거르기),
                          teamstats(팀 경기 기록과 이닝별 점수, 득점 분포 검증)
  Lahman 1871-2025 CSV    SABR Box 공유 폴더(https://sabr.org/lahman-database/)에서 받은 zip을 --lahman-zip으로 넘긴다.
                          Box는 직접 다운로드 주소를 주지 않아 브라우저로 받아야 한다.
                          Batting, Pitching, Fielding, People, Teams, Appearances만 푼다.

받은 zip은 root/_zips에 보관한다.

사용법
  python fetch_mlb.py --start 2015 --end 2025 --root data/raw/pro/mlb
  python fetch_mlb.py --start 2015 --end 2025 --root data/raw/pro/mlb --lahman-zip ~/Downloads/lahman_1871-2025_csv.zip
"""
import argparse
import urllib.request
import zipfile
from pathlib import Path

RETRO = "https://www.retrosheet.org"
RETRO_TABLES = ("plays", "gameinfo", "teamstats")
LAHMAN_TABLES = ("Batting", "Pitching", "Fielding", "People", "Teams", "Appearances")


def extract(zip_path, dest, keep):
    """zip에서 keep에 걸리는 파일만 dest 바로 아래에 푼다(zip 안의 폴더 구조는 버린다)."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            base = Path(name).name
            if base and keep(base):
                (dest / base).write_bytes(z.read(name))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2015)
    ap.add_argument("--end", type=int, default=2025)
    ap.add_argument("--root", default="data/raw/pro/mlb")
    ap.add_argument("--lahman-zip", default=None)
    args = ap.parse_args()

    root = Path(args.root).expanduser()
    zips = root / "_zips"
    zips.mkdir(parents=True, exist_ok=True)

    for y in range(args.start, args.end + 1):
        z = zips / f"{y}csvs.zip"
        if not z.exists():
            print("받는 중", z.name)
            urllib.request.urlretrieve(f"{RETRO}/downloads/{y}/{y}csvs.zip", z)
        extract(z, root / "retrosheet" / "csv" / str(y), lambda b: any(b == f"{y}{t}.csv" for t in RETRO_TABLES))

    if args.lahman_zip:
        src = Path(args.lahman_zip).expanduser()
        if src.resolve() != (zips / src.name).resolve():
            (zips / src.name).write_bytes(src.read_bytes())
        extract(src, root / "lahman", lambda b: b in {f"{t}.csv" for t in LAHMAN_TABLES} or b.startswith("readme"))
    print("완료:", root)


if __name__ == "__main__":
    main()
