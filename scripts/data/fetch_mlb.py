"""MLB 데이터를 retrosheet.org와 SABR(Lahman)에서 내려받아 data/raw/pro/mlb 아래에 푼다.

수집 방법은 파일 다운로드다.
  Retrosheet 시즌별 CSV   https://www.retrosheet.org/downloads/{연도}/{연도}csvs.zip
                          경기 정보, 팀·선수별 경기 기록, 플레이(plays) 등 Retrosheet가 파싱해 둔 표
  Retrosheet 이벤트 파일  https://www.retrosheet.org/events/{연도}eve.zip   (.EVA/.EVN, 로스터)
  Retrosheet 게임로그     https://www.retrosheet.org/gamelogs/gl{연도}.zip
  Retrosheet 인물 정보    https://www.retrosheet.org/downloads/biodata.zip
  Lahman 1871-2025 CSV    SABR Box 공유 폴더(https://sabr.org/lahman-database/)에서 받은 zip을 --lahman-zip으로 넘긴다.
                          Box는 직접 다운로드 주소를 주지 않아 브라우저로 받아야 한다.

사용법
  python fetch_mlb.py --start 2015 --end 2025 --root data/raw/pro/mlb
  python fetch_mlb.py --skip-download --root data/raw/pro/mlb --lahman-zip ~/Downloads/lahman_1871-2025_csv.zip
"""
import argparse
import shutil
import urllib.request
import zipfile
from pathlib import Path

RETRO = "https://www.retrosheet.org"


def retrosheet_files(start, end):
    yield "biodata.zip", f"{RETRO}/downloads/biodata.zip", "retrosheet/biodata"
    for y in range(start, end + 1):
        yield f"{y}csvs.zip", f"{RETRO}/downloads/{y}/{y}csvs.zip", f"retrosheet/csv/{y}"
        yield f"{y}eve.zip", f"{RETRO}/events/{y}eve.zip", f"retrosheet/events/{y}"
        yield f"gl{y}.zip", f"{RETRO}/gamelogs/gl{y}.zip", "retrosheet/gamelogs"


def unpack(zip_path, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2015)
    ap.add_argument("--end", type=int, default=2025)
    ap.add_argument("--root", default="data/raw/pro/mlb")
    ap.add_argument("--zips", default=None, help="이미 받은 zip이 있는 폴더(있으면 다운로드 대신 사용)")
    ap.add_argument("--skip-download", action="store_true")
    ap.add_argument("--lahman-zip", default=None)
    args = ap.parse_args()

    root = Path(args.root).expanduser()
    keep = root / "_zips"
    keep.mkdir(parents=True, exist_ok=True)

    if not args.skip_download or args.zips:
        for name, url, sub in retrosheet_files(args.start, args.end):
            target = keep / name
            if args.zips and (Path(args.zips).expanduser() / name).exists():
                shutil.copy2(Path(args.zips).expanduser() / name, target)
            elif not target.exists():
                print("받는 중", url)
                urllib.request.urlretrieve(url, target)
            unpack(target, root / sub)

    if args.lahman_zip:
        unpack(Path(args.lahman_zip).expanduser(), root / "lahman")
    print("완료:", root)


if __name__ == "__main__":
    main()
