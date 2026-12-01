"""KBO 게임센터 화면이 쓰는 JSON 엔드포인트(경기 목록, 스코어보드)로 경기 기록을 모아 경기당 한 줄의 CSV로 만든다.

사용법
  pip install requests pandas
  python kbo_gamecenter.py fetch --start 2010 --end 2026 --raw data/raw/pro/kbo/gamecenter/kbo_gamecenter_raw_2010_2026.json
  python kbo_gamecenter.py build --raw data/raw/pro/kbo/gamecenter/kbo_gamecenter_raw_2010_2026.json --out data/processed/kbo/kbo_gamelogs_2010_2026.csv

series(SR_ID): 0 정규시즌, 1 시범경기, 3 준플레이오프, 4 와일드카드, 5 플레이오프, 7 한국시리즈
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

BASE = "https://www.koreabaseball.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": BASE + "/Schedule/GameCenter/Main.aspx",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
}
session = requests.Session()
session.headers.update(HEADERS)


def post(path, data, tries=4):
    """게임센터 엔드포인트에 요청하고, 일시적인 실패는 잠시 기다렸다 다시 시도한다."""
    for i in range(tries):
        try:
            r = session.post(BASE + path, data=data, timeout=20)
            r.raise_for_status()
            return r.json()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1 + i)


def games_on(day: str, series: str):
    """하루의 경기 목록을 받는다."""
    j = post("/ws/Main.asmx/GetKboGameList", {"leId": "1", "srId": series, "date": day})
    return j.get("game") or []


def scoreboard(g):
    """경기 하나의 스코어보드(이닝별 점수, 안타, 실책, 볼넷, 경기 시간)를 받는다."""
    j = post(
        "/ws/Schedule.asmx/GetScoreBoardScroll",
        {"leId": "1", "srId": g["SR_ID"], "seasonId": g["SEASON_ID"], "gameId": g["G_ID"]},
    )
    return j


def table_rows(j, key):
    """스코어보드 응답 안의 표 문자열을 셀 텍스트 목록으로 꺼낸다."""
    try:
        return [[c["Text"] for c in r["row"]] for r in json.loads(j[key])["rows"]]
    except Exception:
        return None


def line_string(cells):
    """이닝별 점수 셀을 Retrosheet 라인스코어 문자열로 바꾼다(두 자리 득점은 괄호, 9회말을 치르지 않으면 x)."""
    out = []
    for i, c in enumerate(cells):
        c = c.strip()
        if c in ("-", ""):
            if i == 8:
                out.append("x")
            break
        out.append(f"({c})" if len(c) > 1 else c)
    return "".join(out)


def to_int(s):
    """쉼표가 든 숫자 문자열을 정수로 바꾸고, 바꿀 수 없으면 None을 돌려준다."""
    try:
        return int(str(s).replace(",", ""))
    except (TypeError, ValueError):
        return None


def minutes(hm):
    """'시:분' 문자열을 분으로 바꾼다."""
    try:
        h, m = str(hm).split(":")
        return int(h) * 60 + int(m)
    except ValueError:
        return None


def build_row(g, sb):
    """경기 목록 항목과 스코어보드를 합쳐 경기 한 줄을 만든다."""
    row = {
        "g_id": g["G_ID"],
        "date": f"{g['G_DT'][:4]}-{g['G_DT'][4:6]}-{g['G_DT'][6:]}",
        "season": g["SEASON_ID"],
        "series_id": g["SR_ID"],
        "number": int(g["G_ID"][-1]),  # 0 단일 경기, 1, 2 더블헤더 1, 2차전
        "day_of_week": pd.Timestamp(g["G_DT"]).day_name()[:3],
        "away_team": g["AWAY_ID"],
        "home_team": g["HOME_ID"],
        "away_name": g["AWAY_NM"],
        "home_name": g["HOME_NM"],
        "park": g.get("S_NM"),
        "status": g.get("CANCEL_SC_NM"),
        "away_score": to_int(g.get("T_SCORE_CN")),
        "home_score": to_int(g.get("B_SCORE_CN")),
        "winning_pitcher": (g.get("W_PIT_P_NM") or "").strip() or None,
        "losing_pitcher": (g.get("L_PIT_P_NM") or "").strip() or None,
        "saving_pitcher": (g.get("SV_PIT_P_NM") or "").strip() or None,
    }
    if sb:
        row.update(
            start_time=sb.get("START_TM"),
            end_time=sb.get("END_TM"),
            duration_min=minutes(sb.get("USE_TM")),
        )
        st = minutes(sb.get("START_TM") or g.get("G_TM"))
        row["day_night"] = None if st is None else ("N" if st >= 17 * 60 else "D")
        inn = table_rows(sb, "table2")
        rheb = table_rows(sb, "table3")
        if inn and len(inn) == 2:
            row["away_line"] = line_string(inn[0])
            row["home_line"] = line_string(inn[1])
            row["innings"] = sum(1 for c in inn[0] if c.strip() not in ("-", ""))
        if rheb and len(rheb) == 2:
            for side, r in zip(("away", "home"), rheb):
                row[f"{side}_R"], row[f"{side}_H"], row[f"{side}_E"], row[f"{side}_BB"] = (to_int(x) for x in r[:4])
    return row


def fetch(start, end, series, workers):
    """기간의 모든 날짜에서 경기 목록을 받고, 정상 진행된 경기의 스코어보드를 병렬로 받는다."""
    days = []
    for y in range(start, end + 1):
        d = date(y, 3, 1)
        while d <= date(y, 11, 30):
            days.append(d.strftime("%Y%m%d"))
            d += timedelta(days=1)

    with ThreadPoolExecutor(workers) as ex:
        games = [g for gs in ex.map(lambda d: games_on(d, series), days) for g in gs]
    print(f"일정 {len(games)}경기 확인")

    played = [g for g in games if str(g.get("CANCEL_SC_ID")) == "0"]

    def safe_board(g):
        """스코어보드 하나를 받되 실패하면 건너뛰어 전체 수집이 멈추지 않게 한다."""
        try:
            sb = scoreboard(g)
        except Exception as e:
            print("실패", g["G_ID"], e)
            return g["G_ID"], None
        keep = {k: v for k, v in sb.items() if not k.startswith("table") and not k.endswith("_LK")}
        keep["table2"] = table_rows(sb, "table2")
        keep["table3"] = table_rows(sb, "table3")
        return g["G_ID"], keep

    with ThreadPoolExecutor(workers) as ex:
        boards = {k: v for k, v in ex.map(safe_board, played) if v is not None}
    print(f"스코어보드 {len(boards)}/{len(played)}경기 수집")
    return {"games": games, "boards": boards}


def build(raw):
    """수집한 원본 JSON을 경기당 한 줄의 표로 바꾸며, 취소된 경기도 status 열과 함께 남긴다."""
    rows = []
    for g in raw["games"]:
        sb = raw["boards"].get(g["G_ID"])
        if sb is not None:
            # 원본에는 table2/table3를 셀 텍스트 목록으로 저장해 두었으므로 build_row가 읽는 꼴로 되돌린다.
            sb = dict(sb)
            for key in ("table2", "table3"):
                if isinstance(sb.get(key), list):
                    sb[key] = json.dumps({"rows": [{"row": [{"Text": c} for c in r]} for r in sb[key]]})
        rows.append(build_row(g, sb))
    df = pd.DataFrame(rows).drop_duplicates("g_id").sort_values(["date", "g_id"]).reset_index(drop=True)
    return df


def main():
    """fetch는 원본 JSON을 받고, build는 원본을 게임로그 CSV로 바꾼다."""
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="API에서 원본 JSON을 받는다")
    f.add_argument("--start", type=int, default=2010)
    f.add_argument("--end", type=int, default=2026)
    f.add_argument("--series", default="0")
    f.add_argument("--workers", type=int, default=8)
    f.add_argument("--raw", required=True)
    b = sub.add_parser("build", help="원본 JSON을 게임로그 CSV로 바꾼다")
    b.add_argument("--raw", required=True)
    b.add_argument("--out", required=True)
    args = ap.parse_args()

    # fetch는 원본 JSON을 저장하고, build는 정상 진행 경기 수를 시즌별로 보여 주며 CSV를 저장한다.
    if args.cmd == "fetch":
        raw = fetch(args.start, args.end, args.series, args.workers)
        Path(args.raw).parent.mkdir(parents=True, exist_ok=True)
        Path(args.raw).write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        print(f"저장: {args.raw}")
    else:
        raw = json.loads(Path(args.raw).read_text(encoding="utf-8"))
        df = build(raw)
        played = df[df["status"].eq("정상경기")]
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(args.out, index=False, encoding="utf-8-sig")
        print(f"저장: {args.out} (전체 {len(df)}행, 정상 진행 {len(played)}경기)")
        print(played.groupby("season").size().to_string())


if __name__ == "__main__":
    main()
