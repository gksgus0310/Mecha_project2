# 메카트로닉스 2차 프로젝트: 2축 XY 테이블 제어 (C + Python)

> **현장(2단계)용 간단 버전은 [simple/](simple/README.md)** (파일 3개: `xy.c`, `path.py`, `plot.py`).
> **HILS 실측 결과는 [RESULTS.md](RESULTS.md)**. 데이터와 그래프는 `hils_results/`.
>
> **최종 1단계 답 (12/14): 1차 튜너, 개선 기준 2 % (`AUTO_TUNE_T2.py`) → X P 261.1 / I 0 / D 13.055, Y P 227.62 / I 0 / D 0** (답안지 v6, `hils_results/step1_v6/`). 제어는 PID만 (피드포워드 없음).
> 평가 펌웨어(Eval_2axis) 결과는 `hils_results/eval_firmware/`.

1차 프로젝트 코드(`AUTO_CONTROL_PROJ.c`, `AUTO_TUNE_PROJ.py` 등)를 그대로 쓰고, 2축 제어기와 궤적 생성기를 더한 구성이다.
**라파/피코 없이도** `sim/`의 가상 GPIO로 같은 C 코드를 PC에서 돌릴 수 있다.
실제 wiringPi 3.20으로 컴파일까지는 확인했다. 실제 HILS에서 돌려 보지는 않았다.

| 파일 | 역할 |
| --- | --- |
| `prep_pi.sh` | **Pi에 꽂자마자 실행.** 엔코더 C 모드 전환, 패키지 설치, 빌드, 부호·최고속도 측정 |
| `AUTO_CONTROL_PROJ.c` | 1차 제어기 + 축 선택(`-DAXIS=1/2`), Pico Reset(GPIO25), 폭주 방지 |
| `AUTO_TUNE_PROJ.py` 외 | 1차 자동 튜너·평가 코드 (수정 없음) |
| `XY_CONTROL.c` | 2축 제어기. `pos`(위치 PID), `vel`(속도 PI), `ident`(개환 측정) |
| `gains.conf` | 게인·부호 설정. **현장에서는 이 파일만 고친다** (재컴파일 불필요) |
| `traj.py` | 목표 궤적: step, 사다리꼴, 직선/꺾은선/원 보간, 속도 스텝, 경로 문자열(`path`) |
| `plot_xy.py` | 그래프: 시간 응답 + 두 축 차이, 속도, XY 궤적, 윤곽오차 (+ 윤곽오차 CSV) |
| `ident.py` | `ident` 결과로 엔코더 부호, 최고속도, tau 계산 → `motor.txt` |
| `run_all.sh` | 1단계 2~7번 + 2단계 예시를 한 번에 실행 |
| `make_answer.py` | 결과를 **1단계 답안지 docx에 자동으로 삽입** (`answer_template.docx` 사용) |
| `sim/` | PC 시뮬레이션용 wiringPi 대체 (강의 슬라이드 모터 모델, 216 edge, 가상 시간) |
| `results_sim/` | 시뮬레이션 결과 (참고용, 답 아님) |
| `hils_results/` | HILS 실측 결과 (1단계, FF 비교, 리허설) |
| `pid_compare.sh` | P/PID/PD 비교 |

배선과 단위는 실습 11과 같다. 모터1(X)은 엔코더 17/27, PWM 19/26. 모터2(Y)는 엔코더 23/24, PWM 20/21. Reset은 25번이고 제어주기는 10 ms다. 피치가 1 mm이므로 **1 rev = 1 mm**로 본다.

## HILS 꽂았을 때 순서 (약 30분)

```bash
# 0. 폴더를 Pi로 복사 (GitHub clone 또는 scp/USB)
./prep_pi.sh                                          # 1~2분. 부호가 반대면 gains.conf SIGN_* 수정 후 다시
make axis1 && python3 AUTO_TUNE_T2.py                 # 1번: 모터1 튜닝 (1분, 개선 기준 2 %)
make axis2 && python3 AUTO_TUNE_T2.py                 # 1번: 모터2 튜닝 (1분)
nano gains.conf                                       # POS_X, POS_Y에 Final gains 기입
./run_all.sh                                          # 2~7번 + 2단계 예시 (약 2분) → results/
python3 make_answer.py results --names "이름1, 이름2, 이름3"   # 1단계_답안지_자동.docx
```
- 답안지는 그림과 수치까지만 들어간다. 2·3번의 "비교" 해석 문장은 직접 한두 줄 덧붙인다.
- **연습 펌웨어** `Practice1~3_2axis.uf2`(모터 특성이 다름)로 위 순서를 한 번 더 돌려 보면 12/14 리허설이 된다.
- 엔코더가 안 변하는데 PWM이 40 % 이상이면 0.5초 뒤 스스로 멈추고 `sudo encoder_fix c` 하라고 알려 준다.

## 1단계 문제별 대응

| 문제 | 실행 (run_all이 다 함) | 답안 그림 |
| --- | --- | --- |
| 1. PID 게인 | 1차 자동 튜너, 축별 빌드 | 값만 (`gains.conf`에서) |
| 2. 위치응답 비교 | step 10 mm 두 축 동시 | `Q2_*_time.png` (아래 칸 X−Y) |
| 3. 속도응답 비교 | 3 mm/s 속도 스텝, `vel` 모드 (PI 20/200, 5샘플 차분) | `Q3_*_time.png` |
| 4. 보간 없는 이송 | step (50, 50) | `Q4_*_xy.png` |
| 5. 사다리꼴 X 50 mm | vmax 4 mm/s, amax 20 mm/s² | `Q5_*_time.png`, `Q5_*_vel.png` |
| 6. 직선 보간 | `line 0,0 50,50` | `Q6_Q7_*_xy.png` |
| 7. 윤곽오차 | 6번 결과 | `Q6_Q7_*_contour.png` |

- 보간 방식은 **보간 전 가감속(ADBI)**이다. 경로 길이 s(t)를 사다리꼴로 만든 뒤 x = x0 + s·cosθ, y = y0 + s·sinθ로 나눠 두 축이 동시에 출발하고 동시에 도착한다.
- 윤곽오차는 실제 위치에서 목표 **경로**(시간 아님)까지의 최단거리다.
- 제어는 PID만 쓴다. 피드포워드는 12/14에 코드에서 뺐다 (기본 PID로 평가한다는 공지). 이전 FF 비교 결과와 코드는 `hils_results/ff_compare/`, 커밋 1d48e27에 남아 있다.

## 2단계 (현장) 대응

```bash
python3 traj.py path "L50,50 L0,25"                  # (0,0)→(50,50)→(0,25), 꺾이는 곳에서 자동 정지
python3 traj.py path "C10,0"                         # (0,0)에서 시작, 중심 (10,0) 원 (반시계). 시계: "C10,0,-1"
python3 traj.py path "C10,0" --duration 12           # "12초에 그려라" → vmax 자동
python3 traj.py path "L20,0 A20,10,180 L0,20 A0,10,180"   # 직선+원호 (매끈하면 안 멈춤)
python3 traj.py curve "20-20*cos(t)" "10*sin(t)" 0 2*pi   # 수식 곡선: 타원 (0,0) 시작, 중심 (20,0), 반지름 20/10
python3 traj.py path "Ft|5*sin(2*pi*t/20)|0|40"      # 사인파 (진폭 5, 파장 20 mm). 경로 문자열 안에서도 F로 씀
sudo ./XY_CONTROL pos traj/<이름>.csv
python3 plot_xy.py <결과.csv>                          # XY, 윤곽오차(그림+CSV), 시간응답
```
- 경로 문자열: `Lx,y` 직선, `Acx,cy,deg` 원호(+ 반시계), `Ccx,cy[,바퀴]` 원, `S` 정지, `Fx(t)|y(t)|t0|t1` 수식 곡선.
- 수식 곡선: t는 모양용 매개변수(시간 아님). 곡선 위 점을 0.01 mm 간격으로 찍어 길이 표를 만들고, 다른 경로처럼 거리 s(t)에 사다리꼴을 건다. 시작점이 현재 위치와 다르면 직선으로 먼저 가고, 첨점(하트의 뾰족한 곳 등)에서는 자동 정지. 출력의 `min radius`가 작으면(구심가속도 v²/r가 크면) `--vmax`를 낮춘다.
- PC 시뮬레이션 확인 (HILS 모터 값, P 튜닝값): 타원·사인파·8자 윤곽 RMS P만 6–14 µm → P+FF 약 2 µm. 하트는 첨점 직전에서만 최대 80 µm.

### 경로 GUI (`path_gui.py`)

```bash
python3 path_gui.py        # 노트북에서 (라파에서는 sudo apt install python3-tk)
```
- 오른쪽에서 구간 종류(직선 / 원·원호 / 타원 / 사인파 / 수식 / 정지)를 고르고 값을 넣으면 가운데에 점선으로 바로 보인다. [추가] 또는 Enter로 경로에 붙인다.
- 그래프를 클릭하면 그 좌표(0.5 mm 단위)가 값 칸에 들어간다. 목록에서 구간을 클릭하면 고칠 수 있고, 뒤 구간은 새 끝점에서 다시 이어진다.
- 아래 칸은 속도-시간 그래프와 모터 최고속도 80 % 선. 시간, 축 최고속도, 정지 횟수, 가장 급한 곡선 반지름과 경고를 보여 준다.
- [궤적 저장] → `traj/<이름>.csv` (그대로 `sudo ./XY_CONTROL pos traj/<이름>.csv`). [명령 복사] → 같은 궤적을 만드는 `traj.py path "..."` 명령. 노트북에서 만들고 명령만 라파에 붙여 넣어도 된다.
- 축 속도가 측정 최고속도(`motor.txt`)의 80 %를 넘으면 경고가 뜬다. 그때는 `--vmax`를 낮춘다.
- 감속도를 가속도와 다르게 하려면 `traj_dmax.py` (명령·옵션은 traj.py와 같고 `--dmax`만 추가): `python3 traj_dmax.py path "L50,0" --amax 10 --dmax 40` → 천천히 출발, 빨리 정지. `--dmax`를 빼면 traj.py와 같은 파일이 나온다.
- 모터가 바뀌면: ① `ident`로 최고속도·tau 측정(궤적 속도 상한) → ② 1차 튜너로 X, Y PID 다시 구해 `gains.conf`에 기입 → ③ 경로 실행.

## 시뮬레이션에서 확인한 것 (12/10, 강의 모델 + 모터 4종 변형)

| 확인 | 결과 |
| --- | --- |
| 1차 튜너 (시뮬레이션) | X P 221, Y P 220 (I, D 0). 7회 측정, 1분 |
| 1차 수동 게인 P200 I100 D4로 궤적 추종 | 윤곽 RMS 57~190 µm (P220은 1~25 µm). **I가 추종 중 누적돼 감속 때 넘친다** |
| P 400 / D 8 | 모든 변형에서 오버슈트 ≤ 1.7 %, 추종오차 절반 |
| ident → FF | 추정 최고속도·tau 오차 수 %. 원 추종오차 0.3~0.44 → 0.01 mm, 윤곽 RMS 약 2 µm |
| 두 축 특성이 다를 때 step (50, 50) | 최대 6 mm 휨 (공지 예시와 같은 현상). 직선 보간이면 24 µm |
| 속도 PI | VP 20 / VI 200 / 5샘플: 90 % 도달 0.35 s, 정지 후 흔들림 0.18 mm/s 이내 |
| 엔코더 0 (Simulink 모드) | 0.5 s 만에 자동 정지 |

**시뮬레이션 결과는 답이 아니다.** `Project_2axis.uf2`의 모터 값은 비공개라 1단계 답안 게인과 그림은 HILS에서 다시 찍는다.

## PC 시뮬레이션 (라파/피코 없이)

```bash
./run_all.sh sim && python3 make_answer.py results_sim       # results_sim/, 답안지 미리보기
SIM_J1=6e-4 SIM_B1=2e-3 SIM_J2=3e-4 SIM_K2=0.25 ./XY_CONTROL_SIM pos traj/circle_c10-0_r10.csv  # 다른 모터
SIM_ENC_FLIP2=1 ./XY_CONTROL_SIM ident 50 2                  # 부호 반대 연습
```
- Linux나 WSL의 gcc가 필요하다. 모터 변수: `SIM_J1/J2`, `SIM_B1/B2`, `SIM_K1/K2`, `SIM_R1/R2`, `SIM_DEADBAND`.
- 1차 튜너를 시뮬레이션으로 돌릴 때는 `make sim-axis1`을 한 뒤 `sudo`를 그냥 실행하는 가짜 스크립트를 PATH 앞에 두고 `SIM_REALTIME=1 python3 AUTO_TUNE_PROJ.py`로 실행한다.
