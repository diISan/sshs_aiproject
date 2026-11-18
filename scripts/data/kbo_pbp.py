"""KBO 투구 단위 플레이 기록을 Retrosheet 이벤트 형식에 가깝게 가공한다.

입력
  kbo_pbp_YYYY.parquet        Hugging Face slothman3878/kbo_playbyplay(CC BY 4.0)의 투구 단위 기록, 2023~2026 정규시즌
                              수집 방법은 파일 다운로드다(fetch 명령, 또는 데이터셋 페이지에서 직접 받기).
  kbo_gamelogs_2010_2026.csv  kbo_gamecenter.py build의 출력. 점수 대조에만 쓴다.

출력 (--out 폴더)
  kbo_events_YYYY.csv         타석 단위 이벤트 표 (Retrosheet event file을 표로 펼친 형태)
  re24_YYYY.csv               24개 주자·아웃 상황별 기대 득점표
  (선택) evk/YYYY<팀>.EVK     --evk를 주면 Retrosheet 이벤트 파일 꼴의 텍스트 파일을 홈팀별로 쓴다
  최종 점수가 공식 게임로그와 맞는 경기 수는 화면에만 출력하고, --check-out을 주면 대조표를 파일로 남긴다

사용법
  pip install pandas pyarrow
  python kbo_pbp.py fetch --data-dir data/raw/pro/kbo/pbp
  python kbo_pbp.py build --data-dir data/raw/pro/kbo/pbp --gamelog data/processed/kbo/kbo_gamelogs_2010_2026.csv --out data/processed/kbo/pbp
"""
import argparse
from pathlib import Path

import pandas as pd


# 네이버 투구 결과 코드를 Retrosheet 투구 문자로 옮긴다.
# Retrosheet: B 볼, C 루킹 스트라이크, S 헛스윙, F 파울, L 번트 파울, M 번트 헛스윙, X 인플레이
PITCH_TO_RETRO = {"B": "B", "T": "C", "S": "S", "F": "F", "V": "M", "W": "L", "H": "X"}

# 타석 결과를 Retrosheet 이벤트 코드의 앞부분으로 옮긴다.
# 원자료에 수비수 번호가 없으므로 아웃은 수비 위치 없이 기록한다.
EVENT_TO_RETRO = {
    "single": "S",
    "double": "D",
    "triple": "T",
    "home_run": "HR",
    "walk": "W",
    "hit_by_pitch": "HP",
    "strikeout": "K",
    "field_out": "O",
    "double_play": "DP",
    "triple_play": "TP",
    "sac_bunt": "SH",
    "sac_fly": "SF",
    "field_error": "E",
    "fielders_choice": "FC",
    "catcher_interference": "C",
}

HITS = {"single", "double", "triple", "home_run"}
NOT_AB = {"walk", "hit_by_pitch", "sac_bunt", "sac_fly", "catcher_interference"}


def load_pbp(data_dir: Path, years):
    frames = []
    for y in years:
        p = data_dir / f"kbo_pbp_{y}.parquet"
        if p.exists():
            frames.append(pd.read_parquet(p))
        else:
            print(f"건너뜀: {p} 없음")
    if not frames:
        raise SystemExit("parquet 파일을 찾지 못했습니다. --data-dir 경로를 확인하세요.")
    df = pd.concat(frames, ignore_index=True)
    return df.sort_values(["game_pk", "at_bat_number", "pitch_number"], kind="stable")


def base_state(r1, r2, r3):
    """주자 상황을 Retrosheet에서 흔히 쓰는 '123' 꼴 문자열로 나타낸다. 빈 베이스는 '_'."""
    return "".join(c if pd.notna(v) else "_" for c, v in zip("123", (r1, r2, r3)))


def pitches_to_events(pbp: pd.DataFrame) -> pd.DataFrame:
    """투구 단위 기록을 타석 단위 이벤트 표로 묶는다."""
    pbp = pbp.copy()
    pbp["retro_pitch"] = pbp["pitch_result"].map(PITCH_TO_RETRO).fillna("")
    keys = ["game_pk", "at_bat_number"]

    seq = pbp.groupby(keys, sort=False)["retro_pitch"].agg("".join).rename("pitches")
    n_pitch = pbp.groupby(keys, sort=False)["pitch_number"].max().rename("n_pitches")
    last = pbp.groupby(keys, sort=False).tail(1).set_index(keys)

    ev = last.join(seq).join(n_pitch).reset_index()

    # 마지막 투구 직전 카운트가 Retrosheet play 레코드의 count 칸에 해당한다.
    ev["count"] = ev["balls"].astype("Int64").astype(str) + ev["strikes"].astype("Int64").astype(str)

    intentional = ev["n_pitches"].eq(0) & ev["events"].eq("walk")
    ev["event_cd"] = ev["events"].map(EVENT_TO_RETRO)
    ev.loc[intentional, "event_cd"] = "IW"
    ev["event_cd"] = ev["event_cd"].fillna("NP")  # 타석이 끝나기 전에 이닝이 끝난 경우

    ev["bat_home"] = ev["inning_topbot"].eq("bot").astype(int)
    ev["base_state"] = [base_state(a, b, c) for a, b, c in zip(ev["on_1b"], ev["on_2b"], ev["on_3b"])]
    ev["post_base_state"] = [
        base_state(a, b, c) for a, b, c in zip(ev["post_on_1b"], ev["post_on_2b"], ev["post_on_3b"])
    ]
    ev["outs_on_play"] = ev["post_outs"] - ev["outs_when_up"]
    ev["is_hit"] = ev["events"].isin(HITS).astype(int)
    ev["is_ab"] = (ev["events"].notna() & ~ev["events"].isin(NOT_AB)).astype(int)
    ev["is_pa"] = ev["events"].notna().astype(int)
    ev["g_id"] = ev["game_pk"].str[:13]  # KBO 게임센터의 G_ID와 맞춘 경기 키

    cols = [
        "g_id", "game_pk", "game_date", "away_team", "home_team",
        "inning", "bat_home", "at_bat_number",
        "batter", "batter_name", "stand", "pitcher", "pitcher_name",
        "outs_when_up", "base_state", "on_1b", "on_2b", "on_3b",
        "away_score", "home_score",
        "count", "pitches", "n_pitches",
        "events", "event_cd", "is_pa", "is_ab", "is_hit",
        "runs_scored", "outs_on_play", "post_outs", "post_base_state",
        "post_away_score", "post_home_score",
    ]
    return ev[cols]


def re24(events: pd.DataFrame) -> pd.DataFrame:
    """각 타석 시작 상황에서 그 이닝이 끝날 때까지 나온 득점의 평균으로 24상황 기대 득점표를 만든다."""
    e = events.copy()
    half = ["game_pk", "inning", "bat_home"]
    e["runs_rest"] = e.groupby(half)["runs_scored"].transform(lambda s: s[::-1].cumsum()[::-1])
    # 끝내기처럼 3아웃 전에 끝난 반 이닝은 기대 득점을 왜곡하므로 뺀다.
    e["half_outs"] = e.groupby(half)["post_outs"].transform("max")
    e = e[e["half_outs"].eq(3)]
    table = e.pivot_table(index="base_state", columns="outs_when_up", values="runs_rest", aggfunc="mean")
    order = ["___", "1__", "_2_", "__3", "12_", "1_3", "_23", "123"]
    return table.reindex(order).round(3)


def write_evn(events: pd.DataFrame, out_dir: Path, year: int):
    """Retrosheet 이벤트 파일과 같은 줄 구조로 홈팀별 텍스트 파일을 쓴다.

    원자료에 선발 라인업과 수비 위치가 없어서 start/sub 레코드는 쓰지 않고,
    id·info·play 레코드만 남긴다. play 줄의 형식은 Retrosheet와 같다.
    play,이닝,공격팀(0 원정/1 홈),타자ID,카운트,투구문자열,이벤트
    """
    for home, g in events.groupby("home_team"):
        lines = []
        for gid, game in g.groupby("game_pk", sort=True):
            first = game.iloc[0]
            lines.append(f"id,{gid[:13]}")
            lines.append("version,2")
            lines.append(f"info,visteam,{first.away_team}")
            lines.append(f"info,hometeam,{first.home_team}")
            lines.append(f"info,date,{pd.Timestamp(first.game_date):%Y/%m/%d}")
            lines.append(f"info,number,{gid[12]}")
            for r in game.itertuples(index=False):
                pitches = r.pitches if r.pitches else ""
                lines.append(f"play,{r.inning},{r.bat_home},{r.batter},{r.count},{pitches},{r.event_cd}")
        (out_dir / f"{year}{home}.EVK").write_text("\n".join(lines) + "\n", encoding="utf-8")


def check_against_gamelog(events: pd.DataFrame, gamelog_path: Path) -> pd.DataFrame:
    """투구 기록의 최종 점수가 공식 경기 기록과 맞는지 경기별로 대조한다."""
    gl = pd.read_csv(gamelog_path, dtype={"g_id": str})
    final = events.groupby("g_id").agg(
        pbp_away=("post_away_score", "last"), pbp_home=("post_home_score", "last")
    )
    m = gl.set_index("g_id")[["date", "away_team", "home_team", "away_score", "home_score"]].join(
        final, how="inner"
    )
    m["match"] = (m["pbp_away"] == m["away_score"]) & (m["pbp_home"] == m["home_score"])
    return m.reset_index()


HF = "https://huggingface.co/datasets/slothman3878/kbo_playbyplay/resolve/main/v0/"


def fetch(data_dir: Path, years):
    import urllib.request

    data_dir.mkdir(parents=True, exist_ok=True)
    for name in [f"kbo_pbp_{y}.parquet" for y in years] + ["schema.yaml"]:
        if not (data_dir / name).exists():
            print("받는 중", name)
            urllib.request.urlretrieve(HF + name + "?download=true", data_dir / name)


def build(data_dir: Path, out: Path, years, gamelog: Path, evn: bool, check_out=None):
    out.mkdir(parents=True, exist_ok=True)
    for y in years:
        p = data_dir / f"kbo_pbp_{y}.parquet"
        if not p.exists():
            print(f"{y}: {p.name} 없음, 건너뜀")
            continue
        ev = pitches_to_events(load_pbp(data_dir, [y]))
        ev.to_csv(out / f"kbo_events_{y}.csv", index=False, encoding="utf-8-sig")
        re24(ev).to_csv(out / f"re24_{y}.csv", encoding="utf-8-sig")
        if evn:
            (out / "evk").mkdir(exist_ok=True)
            write_evn(ev, out / "evk", y)
        msg = f"{y}: 타석 {int(ev['is_pa'].sum()):,}개, 경기 {ev['game_pk'].nunique()}개"
        if gamelog and gamelog.exists():
            chk = check_against_gamelog(ev, gamelog)
            if check_out:
                Path(check_out).mkdir(parents=True, exist_ok=True)
                chk.to_csv(Path(check_out) / f"game_check_{y}.csv", index=False, encoding="utf-8-sig")
            msg += f", 공식 점수와 일치 {int(chk['match'].sum())}/{len(chk)}"
        print(msg)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("fetch", "build"):
        p = sub.add_parser(name)
        p.add_argument("--data-dir", default="data/raw/pro/kbo/pbp")
        p.add_argument("--years", default="2023,2024,2025,2026")
    b = sub.choices["build"]
    b.add_argument("--out", default="data/processed/kbo/pbp")
    b.add_argument("--gamelog", default="data/processed/kbo/kbo_gamelogs_2010_2026.csv")
    b.add_argument("--evk", action="store_true", help="Retrosheet 이벤트 파일 꼴의 텍스트 파일도 쓴다")
    b.add_argument("--check-out", default=None, help="공식 점수 대조표를 남길 폴더")
    args = ap.parse_args()

    years = [int(v) for v in args.years.split(",")]
    data_dir = Path(args.data_dir).expanduser()
    if args.cmd == "fetch":
        fetch(data_dir, years)
    else:
        build(data_dir, Path(args.out), years, Path(args.gamelog), args.evk, args.check_out)


if __name__ == "__main__":
    main()
