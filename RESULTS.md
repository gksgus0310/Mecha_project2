# 2차 프로젝트 HILS 실측 결과 (2026-12-12, 2조 한현)

라즈베리파이 4B(`raspberrypi02`) + Pico HILS에서 측정했어요. 코드는 이 폴더의 C와 Python이고, 데이터와 그래프는 모두 `hils_results/`에 있어요.

- 제어주기 10 ms, 엔코더 216 edge/rev, 피치 1 mm (1 rev = 1 mm)
- 배선은 실습 11과 같음. 모터1 = X (엔코더 17/27, PWM 19/26), 모터2 = Y (엔코더 23/24, PWM 20/21), Reset 25
- PWM은 wiringPi softPwm (100 Hz). 피코가 정상으로 읽음 (실습 11 펌웨어에서 50 %를 주면 정확히 최고속도의 절반)

## 0. Project_2axis.uf2 모터 특성 (개환 측정)

`sudo ./XY_CONTROL ident 50 2` → `python3 ident.py`. 30 %와 50 %에서 기울기가 같아서 데드밴드 없는 선형 모터예요.

| 축 | 최고속도 | 시정수 tau | FF KV [%/(mm/s)] | FF KA [%/(mm/s²)] |
| --- | --- | --- | --- | --- |
| X (모터1) | 5.22 mm/s | 약 100 ms | 19.15 | 2.07 |
| Y (모터2) | 6.12 mm/s | 약 65 ms | 16.34 | 1.15 |

X축은 Y축을 싣고 있어서 무겁고 느려요 (공지의 설명과 일치).

## 1. 1단계 결과 (`hils_results/step1/`, 답안지 `1단계_답안지_HILS.docx`)

| 문제 | 방법 | 결과 |
| --- | --- | --- |
| 1. PID 게인 | 1차 자동 튜너(v6) 그대로, 축별 빌드 `-DAXIS=1/2`, 축당 8회 측정 | **X: P 261.1 / I 0 / D 0, Y: P 227.62 / I 0 / D 0** |
| 2. 위치응답 비교 | 10 mm step 두 축 동시 | X 상승 1.53 s, 정착 2.16 s, 오버슈트 2.0 % / Y 상승 1.31 s, 정착 1.69 s, 오버슈트 1.1 %. 차이 최대 1.6 mm |
| 3. 속도응답 비교 | 3 mm/s 속도 스텝, 속도 PI (20/200), 5샘플 위치차로 속도 측정 | X 오버슈트 1.9 %, Y 오버슈트 11 % |
| 4. 보간 없는 이송 | (0,0) → (50,50) step | 직선에서 최대 **5.28 mm** 벗어남 (Y가 먼저 도착) |
| 5. 사다리꼴 X 50 mm | vmax 4 mm/s, amax 20 mm/s², 0.01 s마다 목표 갱신 | 최대 추종오차 0.42 mm |
| 6. 직선 보간 | 보간 전 가감속(ADBI): 경로 길이 s(t)를 사다리꼴로 만들고 x, y로 분배 | 두 축 동시 출발·도착 |
| 7. 윤곽오차 | 실제 위치에서 목표 경로까지의 최단거리 | 최대 85 μm, RMS 8 μm (이동 중에는 1 count = 4.6 μm 수준) |

![보간 없음](hils_results/step1/Q4_step_no_interp/Q4_step_no_interp_xy.png)
![직선 보간 윤곽오차](hils_results/step1/Q6_Q7_linear_interp/Q6_Q7_linear_interp_contour.png)

## 2. 피드포워드 전후 비교 (`hils_results/ff_compare/`)

P는 1단계 튜닝값 그대로 두고, 출력에 `KV·목표속도 + KA·목표가속도`를 더했어요 (`./ff_compare.sh`).

| 궤적 | 추종오차 최대 P만 → P+FF | 윤곽오차 RMS P만 → P+FF | 윤곽오차 최대 P만 → P+FF |
| --- | --- | --- | --- |
| 사다리꼴 X 50 mm | 0.42 → 0.028 mm | 11.1 → 0.6 μm | 116 → 4.6 μm |
| 직선 (0,0)→(50,50) | 0.29 → 0.019 mm | 8.3 → 1.4 μm | 85 → 9.8 μm |
| 꺾은선 (0,0)→(50,50)→(0,25) | 0.37 → 0.028 mm | 8.5 → 1.6 μm | 94 → 10.4 μm |
| 원 (시작 (0,0), 중심 (10,0)) | 0.35 → 0.028 mm | 5.8 → 1.9 μm | 16 → 5.9 μm |

![FF 전후](hils_results/ff_compare/FF_before_after.png)

- P만 쓰면 오차가 있어야 출력이 나와서 항상 약 0.3 mm 늦게 따라가요. FF가 이 지연을 없애요.
- P 400 / D 8 + FF는 오히려 조금 나빴어요 (추종 최대 0.028–0.042 mm). 그래서 **튜너 P + FF가 최종안**이에요.

## 3. 12/14 리허설: 연습 펌웨어 3종 (`hils_results/rehearsal/`)

평가 당일처럼 펌웨어를 바꾸고 `./rehearse.sh <이름>`을 돌렸어요. 순서는 ident로 FF 재측정 → 2단계 예시 두 문제를 FF 없이 한 번, FF로 한 번이에요. P는 1단계 값 그대로예요.

| 펌웨어 | 모터 (최고속도 / tau) | 꺾은선 P만 (추종 최대 / 윤곽 RMS) | 꺾은선 P+FF | 원 P만 | 원 P+FF |
| --- | --- | --- | --- | --- | --- |
| Practice1 | X 6.45 / 140 ms, Y 6.45 / 62 ms | 0.352 mm / 20.0 μm | 0.028 mm / 1.8 μm | 0.318 mm / 13.4 μm | 0.023 mm / 1.9 μm |
| Practice2 | X 6.34 / 63 ms, Y 5.38 / 156 ms | 0.373 mm / 41.4 μm | 0.023 mm / 2.2 μm | 0.543 mm / 29.9 μm | 0.050 mm / 2.1 μm |
| Practice3 | X 4.23 / 82 ms, Y 6.45 / 95 ms | 0.391 mm / 39.7 μm | 0.028 mm / 1.5 μm | 0.377 mm / 30.0 μm | 0.032 mm / 1.9 μm |

- 모터가 바뀌어도 FF를 다시 재면 윤곽 RMS가 약 2 μm로 일정해요. 펌웨어당 리허설에는 약 2분 걸렸어요.
- Practice3는 X 최고속도가 4.23 mm/s라 `traj.py`가 "80 % 초과" 경고를 냈어요. 당일 이 경고가 뜨면 `--vmax`를 낮춰요.
- 피코가 노트북 USB(COM5)에 연결돼 있으면, COM5를 1200 baud로 열었다 닫는 것만으로 BOOTSEL에 들어가요 (버튼 불필요). 리허설 뒤 Project_2axis로 되돌렸어요.

## 4. 12/14 당일 순서

1. 부팅 후 `sudo encoder_fix c` (재부팅하면 Simulink 모드로 돌아감)
2. 평가 펌웨어 적용 → `./prep_pi.sh` → 출력된 `FF_X`, `FF_Y`를 `gains.conf`에 기입
3. 문제마다 FF 0 기준 결과를 먼저 저장 → FF 넣고 비교
4. `python3 traj.py path "..."` → `sudo ./XY_CONTROL pos traj/<이름>.csv` → `python3 plot_xy.py <결과.csv>`

## 5. 재현

```bash
./prep_pi.sh                                  # 엔코더 C 모드, 빌드, ident
make axis1 && python3 AUTO_TUNE_PROJ.py       # 1번 (모터2는 make axis2)
./run_all.sh && python3 make_answer.py results --names "..."
./ff_compare.sh                               # FF 전후 비교
./rehearse.sh practice1                       # 펌웨어 바꾼 뒤 리허설
```
