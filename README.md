# 메카트로닉스 2차 프로젝트: 2축 XY 테이블 제어 (C + Python)

> **현장(2단계)용 간단 버전은 [simple/](simple/README.md)** (파일 3개: `xy.c`, `path.py`, `plot.py`).
> **HILS 실측 결과는 [RESULTS.md](RESULTS.md)** (1단계 답, 피드포워드 전후 비교, 연습 펌웨어 3종 리허설). 데이터와 그래프는 `hils_results/`.

1차 프로젝트 코드(`AUTO_CONTROL_PROJ.c`, `AUTO_TUNE_PROJ.py` 등)를 그대로 쓰고, 2축 제어기와 궤적 생성기를 더한 구성이다.
**라파/피코 없이도** `sim/`의 가상 GPIO로 같은 C 코드를 PC에서 돌릴 수 있다.
실제 wiringPi 3.20으로 컴파일까지는 확인했다. 실제 HILS에서 돌려 보지는 않았다.

| 파일 | 역할 |
| --- | --- |
| `prep_pi.sh` | **Pi에 꽂자마자 실행.** 엔코더 C 모드 전환, 패키지 설치, 빌드, 부호·최고속도 측정 |
| `AUTO_CONTROL_PROJ.c` | 1차 제어기 + 축 선택(`-DAXIS=1/2`), Pico Reset(GPIO25), 폭주 방지 |
| `AUTO_TUNE_PROJ.py` 외 | 1차 자동 튜너·평가 코드 (수정 없음) |
| `XY_CONTROL.c` | 2축 제어기. `pos`(위치 PID + FF), `vel`(속도 PI + FF), `ident`(개환 측정) |
| `gains.conf` | 게인·부호 설정. **현장에서는 이 파일만 고친다** (재컴파일 불필요) |
| `traj.py` | 목표 궤적: step, 사다리꼴, 직선/꺾은선/원 보간, 속도 스텝, 경로 문자열(`path`) |
| `plot_xy.py` | 그래프: 시간 응답 + 두 축 차이, 속도, XY 궤적, 윤곽오차 (+ 윤곽오차 CSV) |
| `ident.py` | `ident` 결과로 엔코더 부호, 최고속도, tau, FF 게인 계산 → `motor.txt` |
| `run_all.sh` | 1단계 2~7번 + 2단계 예시를 한 번에 실행 |
| `make_answer.py` | 결과를 **1단계 답안지 docx에 자동으로 삽입** (`answer_template.docx` 사용) |
| `sim/` | PC 시뮬레이션용 wiringPi 대체 (강의 슬라이드 모터 모델, 216 edge, 가상 시간) |
| `results_sim/` | 시뮬레이션 결과 (참고용, 답 아님) |
| `hils_results/` | HILS 실측 결과 (1단계, FF 비교, 리허설) |
| `ff_compare.sh`, `pid_compare.sh`, `rehearse.sh` | FF 전후 비교, P/PID/PD 비교, 펌웨어 바꾼 뒤 리허설 |

배선과 단위는 실습 11과 같다. 모터1(X)은 엔코더 17/27, PWM 19/26. 모터2(Y)는 엔코더 23/24, PWM 20/21. Reset은 25번이고 제어주기는 10 ms다. 피치가 1 mm이므로 **1 rev = 1 mm**로 본다.

## HILS 꽂았을 때 순서 (약 30분)

```bash
# 0. 폴더를 Pi로 복사 (GitHub clone 또는 scp/USB)
./prep_pi.sh                                          # 1~2분. 부호가 반대면 gains.conf SIGN_* 수정 후 다시
make axis1 && python3 AUTO_TUNE_PROJ.py               # 1번: 모터1 튜닝 (1분)
make axis2 && python3 AUTO_TUNE_PROJ.py               # 1번: 모터2 튜닝 (1분)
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
- 1단계 답은 FF를 0으로 둔 순수 PID로 찍는다. FF는 2단계 개선안으로 쓴다.

## 2단계 (현장) 대응

```bash
python3 traj.py path "L50,50 L0,25"                  # (0,0)→(50,50)→(0,25), 꺾이는 곳에서 자동 정지
python3 traj.py path "C10,0"                         # (0,0)에서 시작, 중심 (10,0) 원 (반시계). 시계: "C10,0,-1"
python3 traj.py path "C10,0" --duration 12           # "12초에 그려라" → vmax 자동
python3 traj.py path "L20,0 A20,10,180 L0,20 A0,10,180"   # 직선+원호 (매끈하면 안 멈춤)
sudo ./XY_CONTROL pos traj/<이름>.csv
python3 plot_xy.py <결과.csv>                          # XY, 윤곽오차(그림+CSV), 시간응답
```
- 경로 문자열: `Lx,y` 직선, `Acx,cy,deg` 원호(+ 반시계), `Ccx,cy[,바퀴]` 원, `S` 정지.
- 축 속도가 측정 최고속도(`motor.txt`)의 80 %를 넘으면 경고가 뜬다. 그때는 `--vmax`를 낮춘다.
- 개선 순서: ① 기준(FF 0) 저장 → ② `ident.py`가 준 `FF_X`/`FF_Y` 넣기 → ③ `POS` P 400 / D 8 (시뮬레이션에서 가장 좋았음, 실제는 P 300부터 떨림 확인).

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
