"""plot.py : log.csv → 그래프 + 오차 수치

  python3 plot.py              → result_xy.png, result_err.png, result_time.png + 콘솔에 최대/RMS
  python3 plot.py ident        → ident 결과: 축별 최고속도, tau, FF 게인(KV, KA)

윤곽오차 = 실제 위치에서 목표 경로(path.csv) 선분들까지의 최단거리.
추종오차 = 같은 시각 목표점과 실제 위치 사이 거리.
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

for f in ["NanumGothic", "Malgun Gothic", "Noto Sans CJK KR"]:          # 한글 글꼴
    if any(f == x.name for x in matplotlib.font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f
        break
plt.rcParams["axes.unicode_minus"] = False

d = np.genfromtxt("log.csv", delimiter=",", names=True)
t = d["t"]

if len(sys.argv) > 1 and sys.argv[1] == "ident":
    for ax, n in (("x", "X"), ("y", "Y")):
        late = t >= t[-1] / 2                             # 뒤쪽 절반 = 정상상태
        v, c = np.polyfit(t[late], d[ax][late], 1)        # 위치 = v t + c
        duty = d["u" + ax][1]
        kv, tau = duty / v, -c / v                        # 직선이 0을 지나는 시각 = tau
        print(f"{n}: 정상속도 {v:.3f} mm/s @ {duty:.0f}% → 최고속도 {100 / kv:.2f} mm/s, tau {tau * 1000:.0f} ms"
              f"  →  KV {kv:.2f}, KA {kv * tau:.3f}" + ("   (부호 반대!)" if v < 0 else ""))
    sys.exit()

path = np.loadtxt("path.csv", delimiter=",", skiprows=1)
a, b = path[:-1], path[1:]
ab = b - a
L2 = np.maximum((ab ** 2).sum(1), 1e-12)
q = np.column_stack([d["x"], d["y"]])
ce = np.empty(len(q))
for i in range(0, len(q), 256):                           # 점-선분 최단거리
    Q = q[i:i + 256, None, :]
    s = np.clip(((Q - a) * ab).sum(2) / L2, 0, 1)
    ce[i:i + 256] = np.sqrt(((a + s[..., None] * ab - Q) ** 2).sum(2)).min(1)
te = np.hypot(d["xr"] - d["x"], d["yr"] - d["y"])

print(f"윤곽오차  최대 {ce.max() * 1000:.1f} um, RMS {np.sqrt(np.mean(ce ** 2)) * 1000:.1f} um")
print(f"추종오차  최대 {te.max():.3f} mm, RMS {np.sqrt(np.mean(te ** 2)):.3f} mm")
print(f"끝점      ({d['x'][-1]:.3f}, {d['y'][-1]:.3f}), 출력 최대 X {abs(d['ux']).max():.0f}% Y {abs(d['uy']).max():.0f}%")

plt.figure(figsize=(6, 6))
plt.plot(path[:, 0], path[:, 1], "k--", lw=1, label="목표 경로")
plt.plot(d["x"], d["y"], lw=1.5, label="실제 궤적")
plt.xlabel("X [mm]"); plt.ylabel("Y [mm]"); plt.axis("equal"); plt.grid(alpha=.3); plt.legend()
plt.tight_layout(); plt.savefig("result_xy.png", dpi=150)

plt.figure(figsize=(9, 4))
plt.plot(t, ce * 1000, label="윤곽오차")
plt.plot(t, te * 1000, alpha=.6, label="추종오차")
plt.xlabel("시간 [s]"); plt.ylabel("오차 [μm]"); plt.grid(alpha=.3); plt.legend()
plt.title(f"윤곽오차 최대 {ce.max() * 1000:.0f} μm, RMS {np.sqrt(np.mean(ce ** 2)) * 1000:.0f} μm")
plt.tight_layout(); plt.savefig("result_err.png", dpi=150)

plt.figure(figsize=(9, 4))
for k, c in (("x", "C0"), ("y", "C3")):
    plt.plot(t, d[k + "r"], "--", color=c, lw=1, label=f"목표 {k.upper()}")
    plt.plot(t, d[k], color=c, label=f"실제 {k.upper()}")
plt.xlabel("시간 [s]"); plt.ylabel("위치 [mm]"); plt.grid(alpha=.3); plt.legend()
plt.tight_layout(); plt.savefig("result_time.png", dpi=150)
np.savetxt("result_error.csv", np.column_stack([t, ce, te]), delimiter=",", fmt="%.5f",
           header="t,contour_error_mm,tracking_error_mm", comments="")
print("saved result_xy.png, result_err.png, result_time.png, result_error.csv")
