"""plot_xy.py : XY_CONTROL 결과 CSV → 그래프(PNG) + 지표 출력

  python3 plot_xy.py <결과.csv> [--path traj/xxx_path.csv] [--out figs/이름] [--title 제목]

결과 파일 이름의 궤적 이름으로 traj/<궤적>_path.csv를 자동으로 찾는다.
그리는 것:
  <out>_time.png     위치(또는 속도) 응답 X, Y + 목표, 아래 칸: 두 축 응답 차이 (X - Y)
  <out>_vel.png      속도-시간 (목표 / 측정)              [pos 모드]
  <out>_xy.png       XY 궤적 + 목표 경로                   [경로가 있을 때]
  <out>_contour.png  윤곽오차-시간 (실제 위치 → 목표 경로 최단거리)
"""
import argparse
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
for f in ["Malgun Gothic", "NanumGothic", "AppleGothic", "Noto Sans CJK KR"]:   # 한글 글꼴(있으면)
    if any(f == x.name for x in matplotlib.font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.alpha"] = 0.3


def read_result(path):
    with open(path) as f:
        meta = f.readline().strip()
    d = np.genfromtxt(path, delimiter=",", names=True, skip_header=1)
    mode = re.search(r"mode (\w+)", meta).group(1) if "mode" in meta else "pos"
    return d, mode, meta


def contour_error(x, y, path):
    return contour_error_nd(np.column_stack([x, y]), path)


def contour_error_nd(points, path):
    path = np.atleast_2d(path)
    if len(path) == 1:
        return np.linalg.norm(points - path[0], axis=1)
    a, b = path[:-1], path[1:]
    ab = b - a
    L2 = (ab ** 2).sum(1)
    L2[L2 == 0] = 1e-12
    out = np.empty(len(points))
    for i in range(0, len(points), 256):
        q = points[i:i + 256, None, :]
        t = np.clip(((q - a) * ab).sum(2) / L2, 0, 1)
        d = np.sqrt(((a + t[..., None] * ab - q) ** 2).sum(2))
        out[i:i + 256] = d.min(1)
    return out


def step_metrics(t, y, target):
    if target == 0:
        return {}
    e = np.abs(y - target)
    band = 0.02 * abs(target)
    out = {"final_err": float(np.mean(e[t >= t[-1] - 0.5])),
           "overshoot_%": float(max(0.0, (np.max(y * np.sign(target)) - abs(target)) / abs(target) * 100))}
    r10 = np.argmax(y * np.sign(target) >= 0.1 * abs(target))
    r90 = np.argmax(y * np.sign(target) >= 0.9 * abs(target))
    out["rise_s"] = float(t[r90] - t[r10]) if r90 > 0 else float("nan")
    outside = np.where(e > band)[0]
    out["settle_s"] = float(t[outside[-1] + 1]) if len(outside) and outside[-1] + 1 < len(t) else (0.0 if not len(outside) else float("nan"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--path", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--title", default=None)
    o = ap.parse_args()

    d, mode, meta = read_result(o.csv)
    if "z" in (d.dtype.names or ()):
        from plot_3axis import render
        try:
            return render(d, mode, o.csv, o.path, o.out, o.title)
        except (ValueError, OSError) as exc:
            ap.error(str(exc))
    t = d["t"]
    stem = Path(o.csv).stem
    traj_name = re.sub(r"^\d{8}_\d{6}_(pos|vel|ident)_", "", stem)
    out = Path(o.out) if o.out else HERE / "figs" / stem
    out.parent.mkdir(parents=True, exist_ok=True)
    title = o.title or stem
    path = None
    pfile = Path(o.path) if o.path else HERE / "traj" / f"{traj_name}_path.csv"
    if pfile.exists():
        path = np.loadtxt(pfile, delimiter=",", skiprows=1)

    print(f"[{stem}] mode {mode}")
    print("  " + meta.lstrip("# "))

    # ---- 1. 시간 응답 + 두 축 차이 (한 축만 움직이면 차이 칸 없음) ----
    single = mode == "pos" and not np.any(d["yr"]) and not np.any(d["vyr"])
    if single:
        fig, ax0 = plt.subplots(figsize=(9, 4.5))
        ax = [ax0, ax0]
    else:
        fig, ax = plt.subplots(2, 1, figsize=(9, 6.5), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    if mode == "vel":
        ax[0].plot(t, d["vxr"], "k--", lw=1, label="목표 속도 X")
        ax[0].plot(t, d["vyr"], "--", color="gray", lw=1, label="목표 속도 Y")
        ax[0].plot(t, d["vx"], color="C0", label="X (모터1)")
        ax[0].plot(t, d["vy"], color="C3", label="Y (모터2)")
        ax[0].set_ylabel("속도 [mm/s = rev/s]")
        ax[1].plot(t, d["vx"] - d["vy"], color="C2")
        ax[1].set_ylabel("vX - vY [mm/s]")
        ss = t >= t[-1] - 1.0
        for k, n in (("vx", "X"), ("vy", "Y")):
            ref = d[k + "r"][np.argmax(np.abs(d[k + "r"]))] if np.any(d[k + "r"]) else 0
            mv = t <= (t[np.nonzero(d[k + "r"])[0][-1]] if np.any(d[k + "r"]) else t[-1])
            v = d[k][mv]; tt = t[mv]
            met = step_metrics(tt, v, ref)
            print(f"  {n}: target {ref:g} mm/s, " + ", ".join(f"{a} {b:.3f}" for a, b in met.items()))
    else:
        ax[0].plot(t, d["xr"], "k--", lw=1, label="목표 X")
        if not single:
            ax[0].plot(t, d["yr"], "--", color="gray", lw=1, label="목표 Y")
        ax[0].plot(t, d["x"], color="C0", label="X (모터1)")
        if not single:
            ax[0].plot(t, d["y"], color="C3", label="Y (모터2)")
            ax[1].plot(t, d["x"] - d["y"], color="C2", label="X - Y")
            ax[1].set_ylabel("X - Y [mm]")
        ax[0].set_ylabel("위치 [mm = rev]")
        if mode == "pos":
            ex, ey = d["xr"] - d["x"], d["yr"] - d["y"]
            print(f"  tracking err max |X| {np.abs(ex).max():.3f}, |Y| {np.abs(ey).max():.3f} mm; final X {d['x'][-1]:.3f} Y {d['y'][-1]:.3f}")
            for k, n in (("x", "X"), ("y", "Y")):
                if np.all(d[k + "r"] == d[k + "r"][0]) and d[k + "r"][0] != 0:
                    met = step_metrics(t, d[k], d[k + "r"][0])
                    print(f"  {n} step: " + ", ".join(f"{a} {b:.3f}" for a, b in met.items()))
    ax[0].legend(ncol=2, fontsize=9)
    ax[1].set_xlabel("시간 [s]")
    ax[0].set_title(title)
    fig.tight_layout()
    fig.savefig(f"{out}_time.png", dpi=150)
    plt.close(fig)

    if mode == "pos" and np.any(d["vxr"] != 0) | np.any(d["vyr"] != 0):
        axes = (("x", "X", "C0"),) if single else (("x", "X", "C0"), ("y", "Y", "C3"))
        fig, ax = plt.subplots(len(axes), 1, figsize=(9, 3.5 * len(axes)), sharex=True, squeeze=False)
        ax = ax[:, 0]
        for i, (k, n, c) in enumerate(axes):
            ax[i].plot(t, d["v" + k + "r"], "k--", lw=1, label=f"목표 속도 {n}")
            ax[i].plot(t, d["v" + k], color=c, label=f"측정 속도 {n}")
            ax[i].set_ylabel(f"v{n} [mm/s]")
            ax[i].legend(fontsize=9)
        ax[-1].set_xlabel("시간 [s]")
        ax[0].set_title(title + " (속도)")
        fig.tight_layout()
        fig.savefig(f"{out}_vel.png", dpi=150)
        plt.close(fig)

    if path is not None and mode == "pos":
        ce = contour_error(d["x"], d["y"], path)
        fig, ax = plt.subplots(figsize=(6.5, 6.5))
        ax.plot(path[:, 0], path[:, 1], "k--", lw=1, label="목표 경로")
        ax.plot(d["x"], d["y"], color="C0", lw=1.5, label="실제 궤적")
        ax.plot(d["x"][0], d["y"][0], "go", label="시작")
        ax.plot(d["x"][-1], d["y"][-1], "rs", label="끝")
        ax.set_xlabel("X [mm]"); ax.set_ylabel("Y [mm]")
        ax.set_aspect("equal", adjustable="datalim")
        ax.legend(fontsize=9)
        ax.set_title(title + " (XY)")
        fig.tight_layout()
        fig.savefig(f"{out}_xy.png", dpi=150)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(9, 3.8))
        ax.plot(t, ce * 1000, color="C1")
        ax.set_xlabel("시간 [s]"); ax.set_ylabel("윤곽오차 [μm]")
        rms, mx = np.sqrt(np.mean(ce ** 2)) * 1000, ce.max() * 1000
        ax.set_title(f"{title} 윤곽오차: 최대 {mx:.0f} μm, RMS {rms:.0f} μm (1 count = {1000 / 216:.1f} μm)")
        fig.tight_layout()
        fig.savefig(f"{out}_contour.png", dpi=150)
        plt.close(fig)
        print(f"  contour error max {mx:.1f} um, RMS {rms:.1f} um")
        np.savetxt(f"{out}_contour.csv", np.column_stack([t, ce]), delimiter=",", fmt="%.5f",
                   header="t,contour_error_mm", comments="")
    print(f"  figures: {out}_*.png")


if __name__ == "__main__":
    sys.exit(main())
