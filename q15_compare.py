"""q15_compare.py : 2단계 15·16번 — overlap(또는 가속도)별 정사각형 결과를 한 장으로 비교

  python3 q15_compare.py <결과1.csv> <결과2.csv> ... [--labels "ov 0,ov 0.5,..."] [--out figs/q15]

결과 CSV = XY_CONTROL 출력 (t, xr, yr, x, y, ...). 윤곽오차는 원래 정사각형 (0,0)-(50,0)-(50,50)-(0,50)까지의
최단거리라서, overlap으로 일부러 깎은 모서리도 오차로 잡힌다 (문제가 묻는 '사각형의 윤곽오차').
그림: <out>_compare.png  (1) XY 전체  (2) 모서리 (50,0) 확대  (3) 윤곽오차-시간  (4) 시간 vs 최대·RMS 윤곽오차
표:   <out>_table.csv / 화면 출력
"""
import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

for f in ["Malgun Gothic", "NanumGothic", "AppleGothic", "Noto Sans CJK KR"]:
    if any(f == x.name for x in matplotlib.font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f
        break
plt.rcParams["axes.unicode_minus"] = False

SQUARE = np.array([[0, 0], [50, 0], [50, 50], [0, 50], [0, 0]], float)


def seg_dist(P, A, B):
    """점들 P에서 선분 AB까지 거리"""
    d = B - A
    u = np.clip(((P - A) @ d) / (d @ d), 0, 1)
    return np.hypot(*(P - (A + np.outer(u, d))).T)


def contour(P, corners):
    return np.min([seg_dist(P, a, b) for a, b in zip(corners[:-1], corners[1:])], axis=0)


def load(f):
    skip = 1 if open(f, encoding="utf-8", errors="ignore").readline().startswith("#") else 0
    d = np.genfromtxt(f, delimiter=",", names=True, skip_header=skip)
    return d["t"], np.c_[d["x"], d["y"]], np.c_[d["xr"], d["yr"]], d["vxr"], d["vyr"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="+")
    ap.add_argument("--labels", default=None)
    ap.add_argument("--points", default="0,0 50,0 50,50 0,50 0,0")
    ap.add_argument("--out", default="q15")
    o = ap.parse_args()
    corners = np.array([[float(v) for v in p.split(",")] for p in o.points.split()])
    labels = o.labels.split(",") if o.labels else [
        (re.search(r"(ov\d+|a\d+)", Path(f).stem) or re.search(r".*", Path(f).stem)).group() for f in o.csv]

    fig, ax = plt.subplots(2, 2, figsize=(13, 10))
    rows = []
    cmap = plt.cm.viridis(np.linspace(0, 0.9, len(o.csv)))
    for f, lab, c in zip(o.csv, labels, cmap):
        t, P, R, vx, vy = load(f)
        moving = np.hypot(vx, vy) > 1e-6
        T = t[np.nonzero(moving)[0][-1]] if moving.any() else t[-1]   # 목표가 멈춘 시각 = 이송 시간
        ce = contour(P, corners) * 1e3
        cr = contour(R, corners) * 1e3                                  # 목표 자체가 깎인 양
        rows.append((lab, T, ce.max(), np.sqrt((ce ** 2).mean()), cr.max()))
        ax[0, 0].plot(P[:, 0], P[:, 1], color=c, lw=1, label=lab)
        ax[0, 1].plot(P[:, 0], P[:, 1], color=c, lw=1.5, label=lab)
        ax[0, 1].plot(R[:, 0], R[:, 1], color=c, lw=0.8, ls="--")
        ax[1, 0].plot(t, ce, color=c, lw=1, label=lab)
    for a in (ax[0, 0], ax[0, 1]):
        a.plot(corners[:, 0], corners[:, 1], "k:", lw=1)
        a.set_aspect("equal"); a.set_xlabel("X [mm]"); a.set_ylabel("Y [mm]"); a.grid(alpha=.3)
    ax[0, 0].set_title("XY 궤적"); ax[0, 0].legend(fontsize=8)
    cx, cy = corners[1]
    ax[0, 1].set_xlim(cx - 1.5, cx + 0.5); ax[0, 1].set_ylim(cy - 0.5, cy + 1.5)
    ax[0, 1].set_title(f"모서리 ({cx:g}, {cy:g}) 확대 (실선 실제, 점선 목표)")
    ax[1, 0].set_xlabel("시간 [s]"); ax[1, 0].set_ylabel("윤곽오차 [µm]"); ax[1, 0].set_title("윤곽오차 (정사각형까지 최단거리)")
    ax[1, 0].grid(alpha=.3); ax[1, 0].legend(fontsize=8)
    Ts = [r[1] for r in rows]
    ax[1, 1].plot(Ts, [r[2] for r in rows], "o-", label="최대 윤곽오차")
    ax[1, 1].plot(Ts, [r[3] for r in rows], "s-", label="RMS 윤곽오차")
    ax[1, 1].plot(Ts, [r[4] for r in rows], "^--", label="목표 경로가 깎인 양")
    for r in rows:
        ax[1, 1].annotate(r[0], (r[1], r[2]), textcoords="offset points", xytext=(4, 4), fontsize=8)
    ax[1, 1].set_xlabel("이송 시간 [s]"); ax[1, 1].set_ylabel("[µm]"); ax[1, 1].set_title("시간 vs 윤곽오차 (교환 관계)")
    ax[1, 1].grid(alpha=.3); ax[1, 1].legend(fontsize=8)
    fig.tight_layout()
    out = Path(o.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(f"{out}_compare.png", dpi=140)
    with open(f"{out}_table.csv", "w", encoding="utf-8") as fp:
        fp.write("case,time_s,contour_max_um,contour_rms_um,ref_cut_max_um\n")
        print(f"{'case':>8} {'시간 s':>7} {'최대 µm':>8} {'RMS µm':>7} {'목표깎임 µm':>10}")
        for r in rows:
            fp.write("%s,%.2f,%.1f,%.1f,%.1f\n" % r)
            print("%8s %7.2f %8.1f %7.1f %10.1f" % r)
    print("그림:", f"{out}_compare.png")


if __name__ == "__main__":
    main()
