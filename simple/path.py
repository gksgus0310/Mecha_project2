"""path.py : 목표 경로 → traj.csv (10 ms 간격 목표 위치·속도·가속도) + path.csv (그림·윤곽오차용 경로)

  python3 path.py
현장에서 고칠 곳: 아래 PATH, VMAX, AMAX 세 줄.

PATH 문법 (현재 위치에서 이어서, 출발은 (0, 0)):
  ("L", x, y)          (x, y)까지 직선
  ("A", cx, cy, deg)   중심 (cx, cy)로 deg도 원호 (+ 반시계, - 시계). 반지름은 현재 위치에서 자동
  ("S",)               여기서 정지
꺾이는 곳에서는 자동으로 멈췄다 출발 (접선이 끊기므로). 매끈하게 이어지면 안 멈춤.

방식: 보간 전 가감속. 구간 길이 L에 대해 s(t)를 사다리꼴(가속 → 등속 → 감속)로 만들고, s를 x, y로 나눈다.
"""
import math

import numpy as np

# ===== 현장에서 여기만 고치면 됨 =====
PATH = [("L", 50, 50), ("L", 0, 25)]       # 예 1: (0,0)→(50,50)→(0,25)
# PATH = [("A", 10, 0, 360)]               # 예 2: (0,0)에서 시작, 중심 (10,0) 원
VMAX = 3.0    # 경로 최고속도 [mm/s]  (모터 최고속도의 60 % 이하 권장)
AMAX = 15.0   # 경로 가속도 [mm/s^2]  (KV*(VMAX + tau*AMAX) < 90 % 되게)
DT = 0.01


def trapezoid(L):
    """길이 L을 사다리꼴 속도로 가는 s, v, a (0.01 s 간격). 짧으면 삼각형."""
    v = min(VMAX, math.sqrt(L * AMAX))        # 최고속도에 못 닿으면 삼각형
    ta = v / AMAX                             # 가속 시간
    T = 2 * ta + (L - v * ta) / v             # 전체 시간
    t = np.append(np.arange(0, T, DT), T)
    s = np.where(t < ta, 0.5 * AMAX * t**2,
        np.where(t < T - ta, 0.5 * v * ta + v * (t - ta), L - 0.5 * AMAX * (T - t)**2))
    vel = np.where(t < ta, AMAX * t, np.where(t < T - ta, v, AMAX * (T - t)))
    acc = np.where(t < ta, AMAX, np.where(t < T - ta, 0.0, -AMAX))
    return s, vel, acc


def segment(p, cmd):
    """구간 하나: 길이와, 거리 s → (위치, 단위접선, 곡률벡터) 함수"""
    if cmd[0] == "L":
        q = np.array(cmd[1:3], float)
        L = float(np.hypot(*(q - p)))
        tan = (q - p) / L
        return L, lambda s: (p + tan * s, tan, np.zeros(2))
    c = np.array(cmd[1:3], float)                       # 원호
    r = float(np.hypot(*(p - c)))
    th0 = math.atan2(p[1] - c[1], p[0] - c[0])
    d = 1.0 if cmd[3] >= 0 else -1.0
    L = r * math.radians(abs(cmd[3]))

    def at(s):
        th = th0 + d * s / r
        rad = np.array([math.cos(th), math.sin(th)])
        return c + r * rad, d * np.array([-rad[1], rad[0]]), -rad / r
    return L, at


# 1) 구간들을 "멈추지 않고 가는 묶음"으로 나눈다
p = np.zeros(2)
moves, cur, last_tan = [], [], None
for cmd in PATH:
    if cmd[0] == "S":
        moves.append(cur); cur, last_tan = [], None
        continue
    L, at = segment(p, cmd)
    if last_tan is not None and np.dot(last_tan, at(0)[1]) < math.cos(math.radians(1)):
        moves.append(cur); cur = []                     # 꺾임 → 정지
    cur.append((L, at))
    p, last_tan = at(L)[0], at(L)[1]
moves.append(cur)

# 2) 묶음마다 사다리꼴 s(t) → x, y
rows, path = [], []
for m in [m for m in moves if m]:
    Ls = np.cumsum([0] + [L for L, _ in m])
    s, v, a = trapezoid(Ls[-1])
    for k in range(0 if not rows else 1, len(s)):               # 앞 묶음 끝점과 겹치는 첫 점은 생략
        i = min(np.searchsorted(Ls, s[k], side="right") - 1, len(m) - 1)
        pos, tan, kap = m[i][1](s[k] - Ls[i])
        vel = v[k] * tan
        acc = a[k] * tan + v[k] ** 2 * kap               # 원호에서는 구심가속도 포함
        rows.append([*pos, *vel, *acc])
    for L, at in m:
        path += [at(x)[0] for x in np.linspace(0, L, max(2, int(L / 0.05)))]

rows = np.array(rows)
t = np.arange(len(rows)) * DT
np.savetxt("traj.csv", np.column_stack([t, rows]), delimiter=",", fmt="%.5f", header="t,xr,yr,vxr,vyr,axr,ayr", comments="")
np.savetxt("path.csv", np.array(path), delimiter=",", fmt="%.5f", header="x,y", comments="")
print(f"traj.csv: {t[-1]:.2f} s, 끝점 ({rows[-1, 0]:.2f}, {rows[-1, 1]:.2f}), 축 최고속도 X {abs(rows[:, 2]).max():.2f} Y {abs(rows[:, 3]).max():.2f} mm/s")
