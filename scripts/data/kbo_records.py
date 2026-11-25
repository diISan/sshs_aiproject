"""KBO 공식 기록실(koreabaseball.com/Record)에서 선수 시즌 기록을 모아 표로 만든다.

수집 방법은 웹 페이지 폼 요청이다. 기록실은 ASP.NET 페이지라 시즌·페이지를 바꿀 때
__VIEWSTATE를 담은 POST 요청을 보내야 하며, 정규시즌(시리즈 0) 전체 선수를 출장 경기 수 순으로 받는다.

받는 페이지
  타자  HitterBasic/Basic1, Basic2   타석·안타·장타·볼넷·삼진 등
  주루  Runner/Basic                 도루 시도·성공·실패
  투수  PitcherBasic/Basic1, Basic2  이닝·볼넷·삼진·피홈런·상대 타자 수 등
  수비  Defense/Basic                포지션별 수비 이닝·실책 등

세부(Detail) 페이지는 이 방식으로 요청하면 빈 표가 와서 받지 않는다.
2026년 11월 확인 기준으로 2019년 HitterBasic/Basic2는 KBO 사이트에서 팀별로 걸러도 빈 표가 온다.
2026-11-18 수집분의 2026 시즌 페이지에는 다른 시즌 페이지가 섞여 있었다(docs/features.md 검증 1). 다시 받을 때는
응답의 선택된 시즌과 페이지 사이의 선수 중복을 확인해, 어긋나면 멈춘다.

사용법
  pip install requests beautifulsoup4 lxml pandas
  python kbo_records.py fetch --start 2010 --end 2026 --raw data/raw/pro/kbo/records/kbo_records_raw_2010_2026.json
  python kbo_records.py fetch --start 2026 --end 2026 --raw data/raw/pro/kbo/records/kbo_records_raw_2010_2026.json   # 2026만 다시 받아 바꿔 넣기
  python kbo_records.py build --raw data/raw/pro/kbo/records/kbo_records_raw_2010_2026.json --out-dir data/processed/kbo
"""
import argparse
import json
import re
from pathlib import Path

import pandas as pd

BASE = "https://www.koreabaseball.com"
P = "ctl00$ctl00$ctl00$cphContents$cphContents$cphContents$"

PAGES = {
    "hitter": ["HitterBasic/Basic1", "HitterBasic/Basic2", "Runner/Basic"],
    "pitcher": ["PitcherBasic/Basic1", "PitcherBasic/Basic2"],
    "defense": ["Defense/Basic"],
}
ID_COLS = ["순위", "선수명", "팀명"]


def parse_table(html):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "lxml")
    head = [th.get_text(strip=True) for th in soup.select("thead th")]
    rows = []
    for tr in soup.select("tbody tr"):
        a = tr.find("a")
        m = re.search(r"playerId=(\d+)", a["href"]) if a else None
        rows.append([m.group(1) if m else ""] + [td.get_text(strip=True) for td in tr.find_all("td")])
    return soup, head, rows


def fetch_page(page, season):
    """한 페이지 종류의 한 시즌 전체 선수를 페이지를 넘겨 가며 받는다."""
    import requests

    url = f"{BASE}/Record/Player/{page}.aspx?sort=GAME_CN"
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0"
    soup, _, _ = parse_table(s.get(url, timeout=20).text)

    form = {i["name"]: i.get("value", "") for i in soup.select("input[type=hidden]") if i.get("name")}
    for sel in soup.select("select"):
        opt = sel.select_one("option[selected]") or sel.select_one("option")
        if opt is not None:
            form[sel["name"]] = opt.get("value", "")
    form.update({
        P + "ddlSeason$ddlSeason": str(season),
        P + "ddlSeries$ddlSeries": "0",
        P + "hfOrderByCol": "GAME_CN",
        P + "hfOrderBy": "DESC",
        "__EVENTTARGET": P + "lbtnOrderBy",
    })

    head, rows, prev = None, [], None
    seen = set()
    for p in range(1, 200):
        form[P + "hfPage"] = str(p)
        soup, h, r = parse_table(s.post(url, data=form, timeout=20).text)
        # 2026-11 수집에서 2026 시즌 요청에 다른 시즌 페이지가 돌아온 적이 있어, 응답에 선택된 시즌을 확인한다.
        sel = soup.select_one(f'select[name="{P}ddlSeason$ddlSeason"] option[selected]')
        if sel is not None and sel.get("value") != str(season):
            raise RuntimeError(f"{page} {season}: 응답의 시즌이 {sel.get('value')}이다")
        if not r or (len(r) == 1 and len(r[0]) < 4):
            break
        key = tuple(x[0] for x in r)
        if key == prev:  # 마지막 페이지를 넘기면 같은 페이지가 반복된다
            break
        prev, head = key, h
        if page != "Defense/Basic" and seen & set(key):
            raise RuntimeError(f"{page} {season} {p}쪽: 앞 페이지와 같은 선수가 다시 나왔다")
        seen |= set(key)
        rows.extend(r)
    return {"head": ["P_ID"] + (head or []), "rows": rows}


def fetch(start, end):
    tables = {}
    for pages in PAGES.values():
        for page in pages:
            for season in range(start, end + 1):
                tables[f"{page}|{season}"] = fetch_page(page, season)
                print(page, season, len(tables[f"{page}|{season}"]["rows"]))
    return {"tables": tables}


def to_frame(t, season):
    df = pd.DataFrame(t["rows"], columns=t["head"][: len(t["rows"][0])] if t["rows"] else t["head"])
    df.insert(1, "season", season)
    return df


def numeric(df, skip):
    for c in df.columns:
        if c in skip:
            continue
        v = pd.to_numeric(df[c].astype(str).str.replace(",", "").replace({"-": None, "": None}), errors="coerce")
        if v.notna().sum() >= df[c].replace({"-": None, "": None}).notna().sum() * 0.9:
            df[c] = v
    return df


def innings_to_outs(s):
    """'123 2/3' 꼴의 이닝을 아웃 수로 바꾼다."""
    s = str(s).strip()
    m = re.match(r"^(\d+)?\s*(?:(\d)/3)?$", s)
    if not m or s == "":
        return None
    return int(m.group(1) or 0) * 3 + int(m.group(2) or 0)


def build(raw, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = raw["tables"]
    seasons = sorted({int(k.split("|")[1]) for k in tables})

    for group, pages in PAGES.items():
        per_season = []
        for season in seasons:
            merged = None
            for page in pages:
                t = tables.get(f"{page}|{season}")
                if not t or not t["rows"]:
                    continue
                df = to_frame(t, season)
                if group == "defense":
                    merged = df
                    break
                if merged is None:
                    merged = df
                else:
                    # 같은 이름의 열(순위·선수명·팀명·AVG 등)은 앞 페이지 것을 쓴다.
                    new = [c for c in df.columns if c not in merged.columns]
                    merged = merged.merge(df[["P_ID", "season"] + new], on=["P_ID", "season"], how="left")
            if merged is not None:
                per_season.append(merged)
        if not per_season:
            continue
        df = pd.concat(per_season, ignore_index=True).drop(columns=["순위"], errors="ignore")
        df = df.rename(columns={"P_ID": "player_id", "선수명": "name", "팀명": "team", "포지션": "pos"})
        df = numeric(df, skip={"player_id", "name", "team", "pos", "IP", "INN"})
        for col in ("IP", "INN"):
            if col in df.columns:
                df[col.lower() + "_outs"] = df[col].map(innings_to_outs)
        path = out_dir / f"kbo_{group}_season_{seasons[0]}_{seasons[-1]}.csv"
        df.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"저장: {path} ({len(df)}행, 열 {len(df.columns)}개)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--start", type=int, default=2010)
    f.add_argument("--end", type=int, default=2026)
    f.add_argument("--raw", required=True)
    b = sub.add_parser("build")
    b.add_argument("--raw", required=True)
    b.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    if args.cmd == "fetch":
        raw = fetch(args.start, args.end)
        # 원본 파일이 이미 있으면 받은 시즌의 표만 바꿔 넣는다(예: 2026만 다시 받기).
        if Path(args.raw).exists():
            old = json.loads(Path(args.raw).read_text(encoding="utf-8"))
            old["tables"].update(raw["tables"])
            raw = {**old, "tables": old["tables"]}
        Path(args.raw).parent.mkdir(parents=True, exist_ok=True)
        Path(args.raw).write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    else:
        build(json.loads(Path(args.raw).read_text(encoding="utf-8")), args.out_dir)


if __name__ == "__main__":
    main()
