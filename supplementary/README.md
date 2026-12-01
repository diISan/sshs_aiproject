# 보조 자료 (다른 브랜치에서 옮긴 것)

최종 결과에 직접 쓰지는 않지만 보고서의 비교 실험이나 발표 준비에 쓸 수 있는 산출물을, 작업 브랜치에서 꺼내 한곳에 모았다. 각 폴더는 원래 저장소 경로를 그대로 유지한다. 다시 실행하려면 폴더 안의 `scripts/`, `results/`, `data/`를 저장소 루트의 같은 위치로 복사한 뒤 저장소 루트에서 실행한다.

zip 파일은 저장소 루트에서 다음 명령으로 만든다. 결과는 `dist/supplementary.zip`이다(`dist/`는 저장소에 올리지 않는다).

```
python scripts/make_supplementary_zip.py
```

DeepAA 실험은 처음 이 폴더에 두었다가, 최종 피처 표로 다시 돌리면서 본 코드(`scripts/models/deepaa.py`, `run_deepaa.py`)와 결과(`results/deepaa/`)로 옮겼다(12/1).

| 폴더 | 원래 브랜치 (커밋, 날짜) | 내용 | 쓰임 |
| --- | --- | --- | --- |
| `ae_k_sweep/` | `claude/exciting-faraday-1rkaqn` (`2e83c97`, 11/26) | 6개 피처 기준선 오토인코더 잠재공간을 k = 2~7로 칠한 그림, 귀무 데이터 잠재공간, 유형 갈라짐 흐름 그림 | 기준선이 k=2를 고른 이유(귀무 대비 실루엣)를 그림으로 설명 |

## ae_k_sweep/

- 실행: `python scripts/model_a/visualize_ae_k.py`. 설명은 `ae_k_sweep/results/baseline_6features/ae_k_sweep/README.md`.
- 해석용 그림이며 유형 선택에는 쓰지 않았다. 타자 2차원 오토인코더 공간은 귀무 데이터도 같은 모양으로 몰려 실루엣이 더 높다는 점을 보여 준다.
