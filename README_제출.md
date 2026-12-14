# 메카트로닉스 2차 프로젝트 소스코드 (2조)

라즈베리파이 4B(제어기)와 Pico HILS(가상 모터 2개)로 2축 XY 테이블을 제어한 코드예요.

- 제어주기 0.01 s, 엔코더 216 edge/rev, 피치 1 mm (1 rev = 1 mm)
- 배선은 실습 11과 같아요. 모터1 = X (엔코더 GPIO17/27, PWM 19/26), 모터2 = Y (엔코더 23/24, PWM 20/21), Pico Reset 25
- PWM은 wiringPi softPwm (100 Hz)
- 언어: C (제어 루프), Python 3 (궤적 생성, 튜너, 그래프)
- 빌드할 때 `-lwiringPi -lm`이 필요해요. MATLAB 엔코더 패치를 한 Pi는 부팅할 때마다 `sudo encoder_fix c`를 먼저 실행해요.

## 1단계: 문항별 사용 파일

| 문항 | 파일 | 실행 |
| --- | --- | --- |
| 1. PID 튜닝 | `AUTO_CONTROL_PROJ.c`, `AUTO_TUNE_T2.py` (1차 튜너, 개선 기준 2 %), `EVALUATOR.py`, `PROJECT_SCORE.py`, `PLOT_GRAPH_PROJ.py` | `make axis1 && python3 AUTO_TUNE_T2.py` (모터1)<br>`make axis2 && python3 AUTO_TUNE_T2.py` (모터2)<br>결과: X P 261.1 / I 0 / D 13.055, Y P 227.62 / I 0 / D 0 → `gains.conf` |
| 2. 위치제어 응답 비교 | `XY_CONTROL.c` (pos 모드), `gains.conf`, `traj.py` | `python3 traj.py step 10 10 --time 3`<br>`sudo ./XY_CONTROL pos traj/step_10_10.csv 1` |
| 3. 속도제어 응답 비교 | `XY_CONTROL.c` (vel 모드: 속도 PI) | `python3 traj.py velstep 3 3 --time 3`<br>`sudo ./XY_CONTROL vel traj/velstep_3_3.csv 1` |
| 4. 보간 없는 이송 | `XY_CONTROL.c`, `traj.py step` | `python3 traj.py step 50 50`<br>`sudo ./XY_CONTROL pos traj/step_50_50.csv 0` |
| 5. 사다리꼴 X 50 mm | `traj.py trap` (0.01 s마다 목표 갱신) | `python3 traj.py trap 50 --vmax 4 --amax 20`<br>`sudo ./XY_CONTROL pos traj/trap_x50.csv` |
| 6. 직선 보간 | `traj.py line` (보간 전 가감속) | `python3 traj.py line 0,0 50,50 --vmax 4 --amax 20`<br>`sudo ./XY_CONTROL pos traj/line_0-0_50-50.csv` |
| 7. 윤곽오차 | `plot_xy.py` (`contour_error`: 실제 위치에서 목표 경로까지의 최단거리) | 6번 결과 CSV로 `python3 plot_xy.py <csv>` |

- `run_all.sh`: 2~7번(그리고 2단계 예시 2개)을 한 번에 실행하고 그래프까지 그려요 (`make pi` → `traj.py` → `XY_CONTROL` → `plot_xy.py`).
- `make_answer.py`: 결과 폴더로 1단계 답안지(docx)를 채워요.
- 제어는 수업에서 배운 PID만 써요 (피드포워드 등 다른 기법 없음).

### 1차 프로젝트 코드에서 바꾼 것

- `AUTO_TUNE_PROJ.py`, `EVALUATOR.py`, `PROJECT_SCORE.py`, `PLOT_GRAPH_PROJ.py`: 1차 저장소 최종본(fbdea64)과 같은 파일이에요.
- `AUTO_TUNE_T2.py` (1단계 답): `AUTO_TUNE_PROJ.py`에서 164번째 줄 `improvement_threshold` 0.03 → 0.02와 로그 문구 "3%" → "2%"만 바꾼 파일이에요 (시간 60 s 등 나머지는 그대로). "새 최고"와 "실패" 판정 기준을 3 %에서 2 %로 낮춘 거예요.
  - 원본(3 %)에서는 X의 D(점수 약 3 % 개선, 오버슈트 2 % → 0 %)가 기준에 걸려 채택되지 않았어요. 같은 게인을 반복 측정한 점수 편차가 1.7~2.5 %라서 2 %는 잡음보다 넓은 기준이에요.
  - 원본(3 %) 결과: X P 261.1 / I 0 / D 0, Y P 227.62 / I 0 / D 0.
- `AUTO_TUNE_T1.py` (비교 실험, 답에는 안 씀): 개선 기준 1 % + 시간 상한 환경변수 `TUNE_BUDGET`. X에 D 13.055, Y에 I 22.762가 붙었지만, Y의 I는 반복 측정으로 보면 잡음 수준이고 보간 경로에서 윤곽오차를 키웠어요 (Q7 RMS 8 → 97 μm).
- `AUTO_CONTROL_PROJ.c`: 제어 식, ISR, 기록은 1차 그대로예요. HILS 2축용으로 아래만 추가했어요.
  - `-DAXIS=1/2`로 축 핀 선택 (모터1 또는 모터2)
  - `-DENC_SWAP` (엔코더 A/B 교환 옵션)
  - 쓰지 않는 축 PWM 핀을 LOW로 유지
  - 시작할 때 Pico Reset(GPIO25) 펄스로 가상 모터 위치·속도 0
  - 폭주 방지 가드: 출력 40 % 이상인데 0.5 s 동안 엔코더 변화가 없으면 정지
- `XY_CONTROL.c`: 1차의 위치 PID(조건부 anti-windup, D항 속도 필터 α 0.2)를 2축으로 확장하고, 목표 궤적 파일을 0.01 s마다 따라가게 만들었어요. 속도제어(PI)와 개환 측정(ident) 모드를 추가했어요.

## 2단계

- 현장용 간단 버전 `simple/`: `xy.c`(제어), `path.py`(경로 → 궤적), `plot.py`(그래프, 오차). 사용법은 `simple/README.md`에 있어요.
- 여러 문제를 한 번에: `problems.txt`에 한 줄씩(`이름 | traj.py 인자`) 적고 `./batch_run.sh problems.txt` → `results_s2/<이름>/`(결과 CSV, 윤곽오차 CSV, 그래프) + `results_s2/summary.md`.
- 전체 툴킷으로도 실행할 수 있어요: `python3 traj.py path "L50,50 L0,25"` → `sudo ./XY_CONTROL pos traj/<이름>.csv` → `python3 plot_xy.py <csv>`
- 모터가 바뀌면 1차 튜너로 PID를 다시 구해 `gains.conf`에 넣어요. `sudo ./XY_CONTROL ident 50 3` + `python3 ident.py <csv>`로 최고속도와 시정수를 재서 궤적 속도 상한을 그 값에 맞춰요.
- 2단계 결과는 `2단계_결과/` 폴더에 있어요 (있을 때).

## 보조 파일

| 파일 | 내용 |
| --- | --- |
| `ident.py` | 개환 50 % 응답에서 엔코더 부호, 최고속도, 시정수 계산 → `motor.txt` |
| `plot_xy.py` | 위치/속도-시간, XY 궤적, 윤곽오차 그래프와 CSV |
| `prep_pi.sh` | Pi 첫 준비 (encoder_fix, 패키지, 빌드, ident) |
| `pid_compare.sh` | P / PID / PD 게인 비교 |
| `traj_dmax.py` | `traj.py`와 같은 명령에 감속도 `--dmax`를 따로 줄 수 있는 버전 |
| `path_gui.py` | 경로(직선, 원호, 수식 곡선 F)를 화면에서 만들고 미리 보는 GUI |
| `fw_cmp.sh`, `pi_flash.sh` | (추가) 펌웨어별 튜너 기준 3/2/1 % 비교, 파이에서 피코 펌웨어 올리기 |
| `fr_tune.py`, `fr_run.sh`, `fr_match.sh` | (추가 비교) 주파수 응답 측정 → 위상 여유 기준 PD 설계 → 두 축 루프 이득 맞춤. 결과는 기본 PID와 비교만 함 |
| `flash_pico.py` | Pico 펌웨어 올리기 (1200 baud 접속으로 BOOTSEL 진입 → uf2 복사) |
| `sim/` | PC 시뮬레이터 (wiringPi 대체, 개발·사전 확인용). `make sim` |
| `traj/` | `traj.py`가 만든 목표 궤적 CSV (t, xr, yr, vxr, vyr, axr, ayr) |
