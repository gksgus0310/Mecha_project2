"""square_overlap.py : 2단계 15·16번 — 꼭짓점에서 다음 구간을 미리 출발시키는(overlap) 정사각형 궤적

  python3 square_overlap.py --overlap 0.5 --vmax 5 --amax 10 --name q15_ov50
  sudo ./XY_CONTROL pos traj/q15_ov50.csv
  python3 plot_xy.py <결과.csv> --path traj/q15_ov50_path.csv

경로 (0,0) → (50,0) → (50,50) → (0,50) → (0,0). 구간마다 사다리꼴 s(t) (traj.trapezoid).
overlap (0~1): 앞 구간 감속 시간 중 얼마만큼을 다음 구간 가속과 겹치는지.
  0   = 앞 구간이 완전히 멈춘 뒤 출발 (꼭짓점 정지, 윤곽오차 최소, 시간 최대)
  1   = 앞 구간이 감속을 시작하는 순간 다음 구간 출발
  >1  = 감속 시작 전(정속 중)부터 다음 구간 출발 (더 빠르고, 모서리가 더 크게 깎임). 예: 2 → 감속 시간 2배만큼 겹침
겹치는 동안 두 구간의 변위를 더하므로 (1번 모터가 감속하는 동안 2번 모터가 가속) 모서리가 둥글어진다.
--points로 다른 다각형도 가능: --points "0,0 25,25 50,0 25,-25 0,0"
"""
import argparse
import math

import numpy as np

import traj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--overlap", type=float, default=0.0)
    ap.add_argument("--vmax", type=float, default=5.0)
    ap.add_argument("--amax", type=float, default=10.0)
    ap.add_argument("--points", default="0,0 50,0 50,50 0,50 0,0")
    ap.add_argument("--name", default=None)
    o = ap.parse_args()
    P = np.array([[float(v) for v in p.split(",")] for p in o.points.split()])
    ov = max(o.overlap, 0.0)

    segs, t0 = [], 0.0
    for a, b in zip(P[:-1], P[1:]):
        L = float(np.hypot(*(b - a)))
        s, v, acc = traj.trapezoid(L, o.vmax, o.amax)
        T = (len(s) - 1) * traj.DT
        u = (b - a) / L
        td = min(o.vmax, math.sqrt(L * o.amax)) / o.amax          # 감속 시간
        segs.append((t0, T, s, v, acc, u))
        t0 += max(T - ov * td, 0.0)                                 # 다음 구간 출발 시각 (앞 구간 시작보다 앞서지는 않게)
    Tend = segs[-1][0] + segs[-1][1]
    t = np.arange(int(round(Tend / traj.DT)) + 1) * traj.DT
    pos = np.tile(P[0], (len(t), 1)).astype(float)
    vel = np.zeros((len(t), 2)); acc2 = np.zeros((len(t), 2))
    for (ts, T, s, v, acc, u) in segs:
        k = np.clip(np.round((t - ts) / traj.DT).astype(int), 0, len(s) - 1)
        active = (t >= ts - 1e-9) & (t <= ts + T + 1e-9)
        pos += np.outer(np.where(t < ts - 1e-9, 0.0, s[k]), u)
        vel += np.outer(np.where(active, v[k], 0.0), u)
        acc2 += np.outer(np.where(active, acc[k], 0.0), u)
    data = np.column_stack([t, pos, vel, acc2])
    path = np.vstack([np.linspace(a, b, max(2, int(np.hypot(*(b - a)) / 0.01))) for a, b in zip(P[:-1], P[1:])])
    name = o.name or f"square_ov{int(round(ov * 100))}_a{o.amax:g}"
    traj.save(name, (data, path), f"(overlap {ov:.2f}, vmax {o.vmax}, amax {o.amax})")


if __name__ == "__main__":
    main()
