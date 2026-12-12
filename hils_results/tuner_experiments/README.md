# 자동 튜너 실험 (2026-12-12, HILS Project_2axis)

1차 튜너 `AUTO_TUNE_PROJ.py`(1차 저장소 fbdea64와 같은 파일)에서 한 줄씩만 바꾼 실험이에요. 요약과 해석은 [RESULTS.md 4-3](../../RESULTS.md)에 있어요.

| 폴더 | 내용 | 바꾼 것 |
| --- | --- | --- |
| `nolimit/` | 시간제한 해제 (X 5분, Y 18.5분) | 177번째 줄 `<= 60.0` → `TUNE_BUDGET` 환경변수 |
| `thresh1/` | 개선·실패 기준 1 % (축당 5분 상한) | 위 + 164번째 줄 `improvement_threshold = 0.03` → `0.01` |
| `q2cmp/` | Q2 10 mm 동시 스텝, 3 % 게인(`g3/`) 대 1 % 게인(`g1/`) 각 3회 | gains.conf만 바꿔 실행 |

- 각 축 폴더: `tuning_*.csv`(튜너 판단 기록), `20*_P*_I*_D*.csv`(회차별 응답), `tune.log`
- 튜너 그래프 HTML(파일당 약 9 MB)은 저장소에서 뺐어요. `python3 PLOT_GRAPH_PROJ.py <csv들>`로 다시 만들 수 있어요.
- `nolimit/axis1/`은 X축 핀이 빠졌던 첫 시도예요 (가드에 걸려 정지). 다시 꽂은 뒤의 결과는 `nolimit/axis1_retry/`에 있어요.
- `scripts/`: Pi의 `~/mecha-project2`에 복사해서 실행해요. `sum_tune.py`와 `metr.py`는 `tuning_*.csv`를 게인별로 요약해요.
