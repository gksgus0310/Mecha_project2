"""
=====================================================================================
path.py : 목표 경로 → traj.csv (xy.c가 10 ms마다 읽을 목표) + path.csv (그림·윤곽오차용 경로 모양)
=====================================================================================

[실행]   python3 path.py
[결과]   traj.csv : t, xr, yr, vxr, vyr, axr, ayr   (10 ms 간격, 위치 mm, 속도 mm/s, 가속도 mm/s^2)
         path.csv : x, y                            (경로 모양을 0.05 mm 간격 점으로)

[원리: 보간 전 가감속 (ADBI)]
  1) 경로를 "멈추지 않고 가는 묶음(move)"으로 나눈다. 꺾이는 곳에서는 멈춰야 하므로 거기서 끊는다.
  2) 묶음마다 경로 길이 L에 대해 거리 s(t)를 사다리꼴 속도로 만든다: 가속 → 등속 → 감속.
  3) 10 ms마다 s를 경로 위의 점 (x, y)로 바꾼다. 직선이면 x = x0 + s·cosθ, y = y0 + s·sinθ.
     → 두 축이 같은 시간표를 따르므로 동시에 출발·도착하고 경로를 벗어나지 않는다.
  4) 피드포워드용으로 목표 속도 = v(t)·접선방향, 목표 가속도 = a(t)·접선방향 + v²·곡률(원호의 구심가속도).

[현장에서 고칠 곳]  바로 아래 PATH, VMAX, AMAX 세 개. 나머지는 안 건드려도 됨.
=====================================================================================
"""
import math

import numpy as np

# ===================================================================================
# 현장에서 여기만 고치면 됨
# ===================================================================================
# PATH : 출발점은 항상 (0, 0) (xy.c가 시작할 때 Pico를 리셋하므로). 명령을 차례로 이어 붙인다.
#   ("L", x, y)          지금 위치에서 (x, y)까지 직선
#   ("A", cx, cy, deg)   지금 위치에서 중심 (cx, cy)를 돌아 deg도 원호. + 반시계, − 시계.
#                        반지름은 (지금 위치 ~ 중심) 거리로 자동. 360이면 한 바퀴, 720이면 두 바퀴
#   ("W", sec)           그 자리에서 sec초 정지 (예: "각 점에서 1초 멈춰라")
#   ("S",)               여기서 일단 정지 (매끈하게 이어지는 곳에서도 멈추고 싶을 때)
#   ("F", "x(t)", "y(t)", t0, t1)   수식 곡선. 식은 문자열, t를 t0 → t1로 (t는 모양용 매개변수, 시간 아님)
#                        좌표는 절대좌표. 시작점이 지금 위치와 다르면 직선으로 먼저 감.
#                        함수: sin cos tan exp log sqrt abs sinh cosh tanh, 상수 pi e, 거듭제곱 ** 또는 ^
#                        뾰족한 점(첨점)이 있는 곡선은 거기서 F를 둘로 나눠 쓰기 (나눈 곳에서 자동 정지)
PATH = [("L", 50, 50), ("L", 0, 25)]       # 예 1: (0,0)→(50,50)→(0,25)
# PATH = [("F", "20 - 20*cos(t)", "10*sin(t)", 0, 2 * math.pi)]   # 타원: (0,0) 시작, 중심 (20,0), X 반지름 20, Y 10
# PATH = [("F", "t", "5*sin(2*pi*t/20)", 0, 40)]                  # 사인파: 진폭 5, 파장 20 mm, x 0 → 40
# PATH = [("F", "10*cos(t)", "5*sin(2*t)", 0, 2 * math.pi)]       # 8자 (리사주). 시작점 (10,0)까지는 직선
# PATH = [("A", 10, 0, 360)]               # 예 2: (0,0)에서 시작, 중심 (10,0) 원 (반시계)
# PATH = [("A", 10, 0, -360)]              # 시계 방향 원
# PATH = [("L", 5, 0), ("A", 10, 0, 360)]  # 시작점이 (0,0)이 아닌 원: 먼저 원 위 점 (5,0)으로 이동 → 중심 (10,0), 반지름 5
# PATH = [("L", 50, 0), ("L", 50, 50), ("L", 0, 50), ("L", 0, 0)]   # 사각형 (꼭짓점마다 자동 정지)
# PATH = [("L", 50, 50), ("W", 1), ("L", 0, 25)]                    # 꺾이는 점에서 1초 정지
# PATH = [("L", 20, 0), ("A", 20, 10, 180), ("L", 0, 20), ("A", 0, 10, 180)]   # 트랙 모양 (안 멈춤)

VMAX = 3.0    # 경로 최고속도 [mm/s].  모터 최고속도(ident)의 60 % 이하로. 넘으면 PWM 포화 → 오차 급증
AMAX = 15.0   # 경로 가속도 [mm/s^2]. KV × (VMAX + tau × AMAX) < 90 % 가 되게 (tau, KV는 ident 결과)
DMAX = AMAX   # 경로 감속도 [mm/s^2]. 기본은 가속도와 같음 (대칭). 예) DMAX = 30 → 빨리 정지
#   예) "원을 정확히 T초에 그려라" → 원 둘레 2πR을 등속으로 T초: VMAX ≈ 2πR / T (가감속 시간만큼 약간 크게)
#   예) "속도 v mm/s로 이동하라" → VMAX = v

DT = 0.01     # 제어주기 10 ms (xy.c와 같아야 함, 고정)


def trapezoid(L):
    """길이 L [mm]을 사다리꼴 속도로 가는 거리 s, 속도 v, 가속도 a 배열 (10 ms 간격).
    너무 짧아서 VMAX에 못 닿으면 꼭대기가 뾰족한 삼각형 프로파일이 된다. 가속은 AMAX, 감속은 DMAX."""
    v = min(VMAX, math.sqrt(2 * L * AMAX * DMAX / (AMAX + DMAX)))   # 실제 최고속도: 가속만 하다 바로 감속해도 L을 다 쓰면 삼각형
    ta, td = v / AMAX, v / DMAX               # 가속 시간, 감속 시간
    T = ta + td + (L - v * ta / 2 - v * td / 2) / v   # 전체 시간 = 가속 + 감속 + 등속(남은 거리 / 속도)
    t = np.append(np.arange(0, T, DT), T)     # 0, 0.01, 0.02, ... , T (마지막 점은 정확히 끝)
    s = np.where(t < ta, 0.5 * AMAX * t**2,                                   # 가속 구간: s = ½at²
        np.where(t < T - td, 0.5 * v * ta + v * (t - ta),                     # 등속 구간
                 L - 0.5 * DMAX * (T - t)**2))                                # 감속 구간 (끝에서 거꾸로)
    vel = np.where(t < ta, AMAX * t, np.where(t < T - td, v, DMAX * (T - t)))
    acc = np.where(t < ta, AMAX, np.where(t < T - td, 0.0, -DMAX))
    return s, vel, acc


F_NAMES = {k: getattr(np, k) for k in ("sin", "cos", "tan", "exp", "log", "sqrt", "abs", "sinh", "cosh", "tanh")}
F_NAMES.update(pi=math.pi, e=math.e)


def curve_xy(cmd, u):
    """("F", x식, y식, t0, t1)의 점들: 식 문자열에 t 값(배열)을 넣어 계산 (^는 거듭제곱 **로 읽음)"""
    u = np.asarray(u, float)
    f = lambda e: np.broadcast_to(eval(str(e).replace("^", "**"), {"__builtins__": {}}, dict(F_NAMES, t=u)), u.shape)
    return np.stack([f(cmd[1]), f(cmd[2])], axis=-1).astype(float)


def segment(p, cmd):
    """구간 하나(직선, 원호, 수식 곡선)를 만든다.
    돌려주는 것: (길이 L, 함수 at(s))
      at(s) = 구간 시작에서 거리 s인 곳의 (위치, 단위접선, 곡률벡터)
      곡률벡터: 직선은 0, 원호는 중심 방향 크기 1/r  (목표 가속도의 구심 성분 v²/r 계산에 씀)"""
    if cmd[0] == "F":                                   # ---- 수식 곡선 ----
        u = np.linspace(cmd[3], cmd[4], 20001)          # t를 촘촘히 나눠 곡선 위 점 2만 개
        q = curve_xy(cmd, u)
        S = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])   # 점마다 누적 경로 길이
        d1 = np.gradient(q, u, axis=0)                  # dp/dt
        d2 = np.gradient(d1, u, axis=0)                 # d²p/dt²
        sp = np.maximum(np.hypot(*d1.T), 1e-12)[:, None]
        tan = d1 / sp                                   # 단위접선
        kap = (d2 - (d2 * tan).sum(1)[:, None] * tan) / sp ** 2   # 곡률벡터 (중심 방향, 크기 1/반지름)
        kap *= np.minimum(1, 20 / np.maximum(np.hypot(*kap.T), 1e-12))[:, None]   # 반지름 0.05 mm 미만은 제한
        f = lambda a, s: np.array([np.interp(s, S, a[:, 0]), np.interp(s, S, a[:, 1])])   # 거리 s → 표에서 찾기

        def at(s):
            tn = f(tan, s)
            return f(q, s), tn / max(float(np.hypot(*tn)), 1e-12), f(kap, s)
        return float(S[-1]), at
    if cmd[0] == "L":                                   # ---- 직선 ----
        q = np.array(cmd[1:3], float)                   # 끝점
        L = float(np.hypot(*(q - p)))                   # 길이
        tan = (q - p) / L                               # 방향 (cosθ, sinθ)
        return L, lambda s: (p + tan * s, tan, np.zeros(2))
    c = np.array(cmd[1:3], float)                       # ---- 원호: 중심 ----
    r = float(np.hypot(*(p - c)))                       # 반지름 = 지금 위치 ~ 중심
    th0 = math.atan2(p[1] - c[1], p[0] - c[0])          # 시작 각도 (중심에서 지금 위치 방향)
    d = 1.0 if cmd[3] >= 0 else -1.0                    # 회전 방향 +1 반시계 / −1 시계
    L = r * math.radians(abs(cmd[3]))                   # 호 길이 = r × 각도[rad]

    def at(s):
        th = th0 + d * s / r                            # 거리 s만큼 간 각도
        rad = np.array([math.cos(th), math.sin(th)])    # 중심→점 단위벡터
        return c + r * rad, d * np.array([-rad[1], rad[0]]), -rad / r
    return L, at


# ===================================================================================
# 1) PATH를 "멈추지 않고 가는 묶음"으로 나누기
# ===================================================================================
p = np.zeros(2)                                         # 지금 위치 (출발 (0,0))
moves, cur, last_tan = [], [], None                     # moves: 묶음 목록, cur: 만들고 있는 묶음
for cmd in PATH:
    if cmd[0] in ("S", "W"):                            # 정지 / 정지 대기
        moves.append(cur); cur, last_tan = [], None
        if cmd[0] == "W":
            moves.append(("wait", cmd[1]))
        continue
    todo = [cmd]
    if cmd[0] == "F":                                   # 곡선 시작점이 지금 위치와 다르면 직선으로 먼저
        q0 = curve_xy(cmd, cmd[3])
        if np.hypot(*(q0 - p)) > 1e-6:
            todo = [("L", *q0), cmd]
    for c in todo:
        L, at = segment(p, c)
        if L < 1e-9:                                    # 길이 0 구간(같은 점으로 이동)은 건너뜀
            continue
        if last_tan is not None and np.dot(last_tan, at(0)[1]) < math.cos(math.radians(1)):
            moves.append(cur); cur = []                 # 앞 구간 끝 방향과 1° 넘게 다르면 꺾임 → 정지
        cur.append((L, at))
        p, last_tan = at(L)[0], at(L)[1]                # 다음 구간은 여기서 시작
moves.append(cur)

# ===================================================================================
# 2) 묶음마다 사다리꼴 s(t) → 10 ms마다 목표 (x, y, vx, vy, ax, ay)
# ===================================================================================
rows, path = [], []
for m in moves:
    if not m:
        continue
    if m[0] == "wait":                                  # 정지 대기: 마지막 위치를 sec초 동안 반복
        last = rows[-1][:2] if rows else [0.0, 0.0]
        rows += [[*last, 0, 0, 0, 0]] * int(round(m[1] / DT))
        continue
    Ls = np.cumsum([0] + [L for L, _ in m])             # 묶음 안 구간 경계까지의 누적 거리
    s, v, a = trapezoid(Ls[-1])                         # 묶음 전체 길이에 사다리꼴
    for k in range(0 if not rows else 1, len(s)):       # 앞 묶음 끝점과 겹치는 첫 점은 생략
        i = min(np.searchsorted(Ls, s[k], side="right") - 1, len(m) - 1)   # s가 몇 번째 구간에 있나
        pos, tan, kap = m[i][1](s[k] - Ls[i])           # 그 구간 안에서의 위치·방향·곡률
        vel = v[k] * tan                                # 목표 속도 벡터
        acc = a[k] * tan + v[k] ** 2 * kap              # 목표 가속도 = 접선 가속 + 구심(원호)
        rows.append([*pos, *vel, *acc])
    for L, at in m:                                     # 그림용 경로 점
        path += [at(x)[0] for x in np.linspace(0, L, max(2, int(L / 0.05)))]

# ===================================================================================
# 3) 저장
# ===================================================================================
rows = np.array(rows, float)
t = np.arange(len(rows)) * DT
np.savetxt("traj.csv", np.column_stack([t, rows]), delimiter=",", fmt="%.5f",
           header="t,xr,yr,vxr,vyr,axr,ayr", comments="")
np.savetxt("path.csv", np.array(path), delimiter=",", fmt="%.5f", header="x,y", comments="")
print(f"traj.csv: {t[-1]:.2f} s, 끝점 ({rows[-1, 0]:.2f}, {rows[-1, 1]:.2f}), "
      f"축 최고속도 X {abs(rows[:, 2]).max():.2f} Y {abs(rows[:, 3]).max():.2f} mm/s")
if t[-1] > 119:
    print("경고: 120 s 넘음 → xy.c의 MAXN을 늘리거나 VMAX를 올리기")
