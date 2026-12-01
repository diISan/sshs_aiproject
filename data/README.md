# 데이터

가공 결과(`data/processed/`)와 KBO 원본(`data/raw/pro/kbo/`)은 저장소에 함께 올린다. MLB 원본(`data/raw/pro/mlb/`)과 야구부 원본(`data/raw/school/`)은 `.gitignore`로 제외한다. 자세한 기준은 아래 '저장소에 올리는 데이터'에 있다. 프로 데이터는 KBO와 MLB를 쓰고, NBA는 보류한다(이전 산출물은 `archive/nba-model-a/`).

| 데이터 | 출처 | 위치 | 쓰임 |
| --- | --- | --- | --- |
| 프로 선수 시즌 기록 | KBO 기록실, Lahman Batting·Pitching·Fielding·Appearances·People | `raw/pro/kbo/records/`, `raw/pro/mlb/lahman/` | 모델 A 선수 유형 정의, 모델 B 학습 |
| 프로 팀 경기 기록 | KBO 게임센터, Retrosheet teamstats·gameinfo, Lahman Teams | `raw/pro/kbo/gamecenter/`, `raw/pro/mlb/retrosheet/csv/`, `raw/pro/mlb/lahman/` | 시뮬레이터 득점 분포 검증, 팀 유형 지도 |
| 프로 플레이 기록 | KBO 플레이별 기록(Hugging Face), Retrosheet plays | `raw/pro/kbo/pbp/`, `raw/pro/mlb/retrosheet/csv/` | 시뮬레이터 진루 규칙 추정 |
| 선수 유형 설문 | 부원 자기평가 + 동료평가 (+지도교사) | `raw/school/` | 모델 B 입력 |
| 간단한 연습 측정 (선택) | 연습 중 직접 측정 | `raw/school/` | 설문 보정 |
| 야구부 기록지 | 스코어북 0~2경기 | `raw/school/` | 시뮬레이터 수준 보정과 점검 |

## 저장소에 올리는 데이터

클라우드 세션, Colab, 팀원이 같은 입력을 쓰도록 모델에 필요한 표는 저장소에 둔다. 2026-11-25 기준 올린 데이터는 약 160MB이고, 파일 하나의 최대 크기는 약 22MB다. GitHub는 100MB가 넘는 파일을 받지 않으므로, 새로 추가하는 파일도 그 아래로 유지한다.

| 위치 | 저장소 | 이유 |
| --- | --- | --- |
| `processed/features/` | 올림 (약 40MB) | 모델 A·B와 시뮬레이터의 공통 입력 |
| `processed/kbo/` | 올림 (약 34MB) | KBO 가공 결과. 피처 표를 다시 만들 때 필요 |
| `processed/model/` | 올림 (생기면) | 모델 A 유형 결과. 모델 B와 시뮬레이터가 읽음 |
| `raw/pro/kbo/` | 올림 (약 88MB) | KBO 사이트에서 직접 수집한 원본이라 다시 받기 어려움 |
| `raw/pro/mlb/` | 제외 (약 1.4GB) | `fetch_mlb.py`로 다시 받을 수 있고 용량이 큼. 피처 표를 다시 만들거나 합계 대조를 하려면 로컬에서 받아 둔다 |
| `raw/school/` | 제외 | 설문 응답과 이름-익명 코드 대응표 |

`build_features.py`의 `BUILD_CACHE` 파일(`*.pkl`)도 제외한다.

## 프로 데이터 출처와 수집 방법

출처마다 수집 방법을 하나로 정했다. 코드는 `scripts/data/`에 있고, 저장소 루트에서 실행한다.

| 리그 | 출처 | 방법 | 범위 | 원본 위치 | 스크립트 |
| --- | --- | --- | --- | --- | --- |
| KBO | 게임센터 경기 목록·스코어보드 (koreabaseball.com `/ws/Main.asmx/GetKboGameList`, `/ws/Schedule.asmx/GetScoreBoardScroll`) | API | 2010~2026 정규시즌 | `raw/pro/kbo/gamecenter/kbo_gamecenter_raw_2010_2026.json` | `kbo_gamecenter.py` |
| KBO | 기록실 선수 시즌 기록 (타자 기본, 주루, 투수 기본, 수비) | 웹 폼 요청 | 2010~2026 정규시즌 | `raw/pro/kbo/records/kbo_records_raw_2010_2026.json` | `kbo_records.py` |
| KBO | Hugging Face `slothman3878/kbo_playbyplay` v0 (네이버 문자중계 기반, CC BY 4.0) | 파일 다운로드 | 2023~2026 정규시즌, 투구 단위 | `raw/pro/kbo/pbp/kbo_pbp_YYYY.parquet`, `schema.yaml` | `kbo_pbp.py` |
| MLB | Retrosheet 시즌별 CSV (retrosheet.org/downloads) 중 plays·gameinfo·teamstats | 파일 다운로드 | 2015~2025 | `raw/pro/mlb/retrosheet/csv/YYYY/` | `fetch_mlb.py` |
| MLB | Lahman Baseball Database 2025년판 (sabr.org/lahman-database, CSV) 중 Batting·Pitching·Fielding·People·Teams·Appearances | 파일 다운로드 | 1871~2025 | `raw/pro/mlb/lahman/` | `fetch_mlb.py --lahman-zip` |

내려받은 zip 원본은 `raw/pro/mlb/_zips/`에 보관하고, 계획서에서 쓰는 표만 압축을 푼다. Retrosheet 이벤트 파일·게임로그와 선수 경기별 CSV(batting·pitching·fielding)는 plays·teamstats와 Lahman이 대신하므로 풀지 않는다. 범위는 KBO 10구단 체제가 시작된 2015년에 맞춰 MLB를 2015년부터 받았고, 필요하면 `--start`로 늘린다.

### 가공 결과 (`data/processed/`)

| 파일 | 만드는 명령 | 내용 |
| --- | --- | --- |
| `kbo/kbo_gamelogs_2010_2026.csv` | `python scripts/data/kbo_gamecenter.py build --raw ... --out ...` | 경기당 한 줄, Retrosheet식 라인스코어(`01000000x`), R/H/E/BB, 승·패·세이브 투수 |
| `kbo/kbo_hitter_season_2010_2026.csv` 등 | `python scripts/data/kbo_records.py build --raw ... --out-dir data/processed/kbo` | 선수-시즌 한 줄, 타자(주루 포함)·투수·수비 |
| `kbo/pbp/kbo_events_YYYY.csv`, `re24_YYYY.csv` | `python scripts/data/kbo_pbp.py build` | 타석 단위 이벤트 표(Retrosheet식 투구 문자열·이벤트 코드 포함), 24상황 기대 득점표 |

### 받은 결과와 주의할 점 (2026-11-18 수집)

- KBO 게임로그: 정상 진행 11,388경기. 시즌별 경기 수가 정규시즌 일정과 같다(2010~2012 532, 2013~2014 576, 2015~2026 720). 경기 목록에는 우천 취소 경기도 들어 있어서 `status`가 `정상경기`인 행만 실제 경기다. 이닝별 점수 합은 모든 경기에서 최종 점수와 같다.
- **KBO 2026 선수 시즌 기록은 쓸 수 없다(2026-11-25 확인).** 2026으로 받은 기록실 페이지에 2023~2025 페이지가 섞여 들어와 같은 선수가 두 번 나오고 타석 합계가 69,119로 부풀어 있다. 모델은 KBO 2026을 빼고 쓰며, 로컬에서 `kbo_records.py fetch --start 2026 --end 2026`으로 다시 받아야 한다(`docs/features.md` 검증 1).
- KBO 선수 시즌 기록: 타자 5,857행, 투수 4,173행, 수비 13,690행(선수-시즌-포지션). 2019년 타자 Basic2(BB, IBB, HBP, SO, GDP 등)는 KBO 사이트가 빈 표를 돌려줘서 비어 있다. 2019년을 모델 A에 쓰려면 이 항목을 빼거나 2019년을 제외한다.
- KBO 플레이별 기록: 2023~2025 각 720경기, 2026은 7월 26일까지 470경기다. 비공식 데이터이며 2022년 이전은 없다. 네 시즌 모든 경기의 최종 점수가 공식 게임로그와 일치했다(`kbo_pbp.py build`가 매번 출력하며, `--check-out`으로 대조표를 남길 수 있다). 도루는 이벤트 코드에 없어서 주력 지표는 기록실 주루 기록(SBA, SB, CS)을 쓴다.
- KBO 팀 코드는 게임센터, 기록실, 플레이별 기록이 같은 체계를 쓴다(SS, KT, HT, LG, OB, SK, LT, NC, HH, WO). 구단 이름이 바뀌어도 코드는 이어진다(SSG는 SK, 넥센·키움은 WO).
- Retrosheet 시즌별 CSV 7개 파일 중 plays, gameinfo, teamstats만 남겼다. `plays.csv`에는 플레이 전후 주자(`br1_pre`~`br3_post`)와 아웃 수가 있어 진루 규칙 추정에 바로 쓸 수 있다. 정규시즌 외에 올스타·포스트시즌 경기도 들어 있으므로 `gameinfo.csv`의 `gametype == "regular"`로 거른다(2025년 정규시즌 2,430경기).
- Retrosheet 자료를 쓸 때는 Retrosheet가 요구하는 출처 문구를 보고서에 넣는다.

## 정리된 피처 표 (`data/processed/features/`)

`python scripts/data/build_features.py`로 위 가공 결과에서 선수-시즌 피처 표를 만든다. 파크팩터와 리그·시즌 대비 보정이 모두 들어가며, 모델은 이 표만 읽는다. 피처 정의, 보정 방법, 남은 검증은 `docs/features.md`에 정리했다.

## 시뮬레이터와 예시 설문

| 경로 | 만드는 명령 | 내용 |
| --- | --- | --- |
| `processed/sim/transition_rules.{npz,csv}`, `rules_meta.json` | `python scripts/sim/simulator.py rules` | KBO 플레이 기록 2023~2026에서 센 상태 전이표(타석 결과 × 주자 × 아웃 → 다음 주자, 늘어난 아웃, 득점) |
| `processed/sim/item_correction.json` | `python scripts/sim/simulator.py validate` | 유형 가중 분포에 더하는 설문 문항 보정 계수(타자·투수) |
| `example/school_survey_example.csv` | `python scripts/data/example_survey.py` | 예시 설문. 가상 야구부 타자 12명·투수 5명의 평가자별 응답(실제 부원 아님) |
| `example/school_roster_truth.csv` | 같은 명령 | 예시 설문을 만들 때 정한 부원별 능력 수준과 역할 |
| `processed/model/school_type_probs_example.csv` | `python scripts/models/model_b.py predict --survey data/example/school_survey_example.csv --out ...` | 예시 설문의 부원별 유형 확률 |

## 야구부 데이터 취급

- 설문은 참여 동의를 받고, 이름 대신 익명 코드를 쓴다.
- 이름과 익명 코드의 대응표는 저장소에 올리지 않는다.
- 결과는 야구부 내부와 수업 제출에만 사용한다.
