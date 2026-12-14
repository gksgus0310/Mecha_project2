"""q8_compare.py : 5번(두 모터 같은 PID)과 7번(모터2 PID 따로)의 경로오차 비교 그림
  python3 q8_compare.py <q5 폴더> <q7 폴더> <경로 path.csv> <출력 폴더>"""
import sys, glob
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).parent))
from plot_xy import read_result, contour_error
for f in ("NanumGothic", "Noto Sans CJK KR"):
    from matplotlib import font_manager
    if any(f in x.name for x in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f; break
plt.rcParams["axes.unicode_minus"] = False
a, b, pathf, out = sys.argv[1:5]
out = Path(out); out.mkdir(parents=True, exist_ok=True)
path = np.genfromtxt(pathf, delimiter=",", names=True)
P = np.column_stack([path["x"], path["y"]])
res = {}
for lab, d in (("5번: 모터2도 모터1 PID", a), ("7번: 모터2 PID 따로", b)):
    f = sorted(glob.glob(d + "/2026*.csv"))[-1]
    r, mode, meta = read_result(f)
    ce = contour_error(r["x"], r["y"], P) * 1000
    res[lab] = (r, ce, meta)
fig, ax = plt.subplots(1, 3, figsize=(15, 4.5))
lines = ["# 8번: 5번과 7번 경로오차 비교", "", "| 경우 | 게인 (X / Y) | 경로오차 최대 [μm] | RMS [μm] |", "| --- | --- | --- | --- |"]
for lab, (r, ce, meta) in res.items():
    ax[0].plot(r["t"], ce, label=lab)
    ax[1].plot(r["x"], r["y"], label=lab)
    ax[2].plot(r["x"], r["y"], label=lab)
    g = meta.split("P/I/D ")[1].split(", VEL")[0] if "P/I/D" in meta else ""
    lines.append(f"| {lab} | {g} | {ce.max():.1f} | {np.sqrt(np.mean(ce ** 2)):.1f} |")
ax[1].plot(P[:, 0], P[:, 1], "k--", lw=0.8, label="목표 경로"); ax[2].plot(P[:, 0], P[:, 1], "k--", lw=0.8)
ax[0].set_xlabel("t [s]"); ax[0].set_ylabel("경로오차 [μm]"); ax[0].set_title("경로오차 (실제 위치 → 목표 직선 최단거리)"); ax[0].legend(); ax[0].grid(alpha=0.3)
ax[1].set_xlabel("x [mm]"); ax[1].set_ylabel("y [mm]"); ax[1].set_title("XY 궤적"); ax[1].axis("equal"); ax[1].legend(fontsize=8)
ax[2].set_xlim(20, 30); ax[2].set_ylim(20, 30); ax[2].set_title("XY 확대 (20~30 mm)"); ax[2].set_xlabel("x [mm]")
fig.tight_layout(); fig.savefig(out / "q8_path_error_compare.png", dpi=120)
(out / "result.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
