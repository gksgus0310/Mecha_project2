# 현장용 간단 버전 (파일 3개)

전체 툴킷(상위 폴더)과 같은 제어를 파일 3개로 줄였어요. 2단계에서는 이걸 고쳐서 써요.

| 파일 | 줄 수 | 고칠 곳 |
| --- | --- | --- |
| `xy.c` | 약 130 | 맨 위 게인 `KP KI KD KV KA` (X, Y) |
| `path.py` | 약 90 | 맨 위 `PATH`, `VMAX`, `AMAX` |
| `plot.py` | 약 70 | 없음 |

## 순서 (평가 펌웨어 올린 뒤)

```bash
sudo encoder_fix c                         # 부팅마다
gcc -O2 -o xy xy.c -lwiringPi -lm
sudo ./xy ident 50 && python3 plot.py ident # 최고속도, tau, KV, KA 출력
# → xy.c 맨 위 KV, KA에 넣고 다시 gcc. tau > 200 ms면 KP는 1차 튜너로 다시
# → path.py의 VMAX ≤ 최고속도 × 0.6, AMAX는 KV*(VMAX + tau*AMAX) < 90
python3 path.py                            # traj.csv, path.csv
sudo ./xy                                  # log.csv
python3 plot.py                            # result_xy.png, result_err.png, result_time.png, result_error.csv
```

문제마다 결과 파일을 폴더로 옮겨 두기: `mkdir q1 && mv log.csv traj.csv path.csv result_* q1/`

## 제어 식 (축마다, 10 ms마다)

```
e = 목표위치 − 위치
u = KP·e + KI·∫e + KD·(목표속도 − 속도) + KV·목표속도 + KA·목표가속도      [PWM %, ±100 제한]
```

- 앞의 세 항은 PID 피드백, 뒤의 두 항은 피드포워드예요. KV = 100 / 최고속도, KA = KV · tau.
- 궤적: 구간 길이에 사다리꼴 속도를 먼저 걸고 x, y로 나눠요 (보간 전 가감속). 꺾이는 곳에서는 멈췄다 가요.
- 안전장치: 출력 40 % 이상인데 0.5초 동안 엔코더가 안 변하면 멈춰요 (`encoder_fix c` 안 했을 때).

## PATH 예

```python
PATH = [("L", 50, 50), ("L", 0, 25)]                      # 꺾은선
PATH = [("A", 10, 0, 360)]                                # (0,0) 시작, 중심 (10,0) 원, 반시계
PATH = [("A", 10, 0, -360)]                               # 시계 방향
PATH = [("L", 50, 0), ("L", 50, 50), ("L", 0, 50), ("L", 0, 0)]   # 사각형
PATH = [("L", 20, 0), ("A", 20, 10, 180), ("L", 0, 20), ("A", 0, 10, 180)]  # 트랙 (안 멈춤)
PATH = [("F", "20 - 20*cos(t)", "10*sin(t)", 0, 2 * math.pi)]   # 타원: (0,0) 시작, 중심 (20,0), 반지름 X 20 / Y 10
PATH = [("F", "t", "5*sin(2*pi*t/20)", 0, 40)]                  # 사인파: 진폭 5, 파장 20 mm
PATH = [("F", "10*cos(t)", "5*sin(2*t)", 0, 2 * math.pi)]       # 8자: 시작점 (10,0)까지는 직선으로 먼저
```

`("F", x식, y식, t0, t1)`의 t는 모양을 정하는 매개변수예요 (시간 아님). 속도는 다른 경로처럼 사다리꼴로 정해져요. 뾰족한 점이 있으면 거기서 F를 두 개로 나눠 쓰면 그 점에서 멈춰요.

## HILS 확인 (12/12, Project_2axis, KP 261.1 / 227.62)

| 경로 | 설정 | 윤곽오차 최대 / RMS | 추종오차 최대 |
| --- | --- | --- | --- |
| (0,0)→(50,50)→(0,25), VMAX 3 | P만 | 80 / 6.1 μm | 0.300 mm |
| 원, 중심 (10,0), VMAX 3 | P + FF (ident 값) | 5.8 / 1.8 μm | 0.018 mm |

전체 툴킷과 같은 수준이에요. 데이터: `../hils_results/simple_check/`.
