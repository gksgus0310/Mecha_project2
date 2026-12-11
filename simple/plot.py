"""
=====================================================================================
plot.py : log.csv(xy.c 기록) → 그래프 + 오차 수치
=====================================================================================

[실행]
  python3 plot.py          궤적 결과: result_xy.png, result_err.png, result_time.png, result_error.csv
                           + 콘솔에 윤곽오차·추종오차 최대/RMS, 끝점, 출력 최대
  python3 plot.py ident    "sudo ./xy ident 50" 결과: 축별 최고속도, tau, KV, KA (xy.c에 복사)

[오차 두 가지]
  윤곽오차 = 실제 위치에서 목표 "경로"(path.csv)까지의 최단거리.  늦게 가도 경로 위면 0. (공지의 정의)
  추종오차 = 같은 "시각"의 목표점과 실제 위치 사이 거리.        늦게 가면 커짐.

[자주 고칠 곳]
  - 그래프 제목·축 이름: plt.title / plt.xlabel 줄
  - 특정 구간만 보고 싶을 때: 아래 "구간 선택" 주석 참고
=====================================================================================
"""
import sys

import matplotlib
matplotlib.use("Agg")                     # 화면 없이 PNG로 저장 (SSH에서도 동작)
import matplotlib.pyplot as plt
import numpy as np

for f in ["NanumGothic", "Malgun Gothic", "Noto Sans CJK KR"]:          # 한글 글꼴 (있는 것 사용)
    if any(f == x.name for x in matplotlib.font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = f
        break
plt.rcParams["axes.unicode_minus"] = False

d = np.genfromtxt("log.csv", delimiter=",", names=True)     # 열: t, xr, yr, x, y, ux, uy
t = d["t"]
# 구간 선택 예) 2초 이후만 보기:  m = t >= 2; d = d[m]; t = t[m]

# ===================================================================================
# ident 모드 : 개환 응답에서 모터 특성 추정
#   모터는 1차계: 일정 출력을 주면 속도가 tau 시정수로 올라가 최고속도에 수렴.
#   정상상태의 위치는 직선 x = v·(t − tau) → 기울기 v = 정상속도, 시간축 절편 = tau.
# ===================================================================================
if len(sys.argv) > 1 and sys.argv[1] == "ident":
    for ax, n in (("x", "X"), ("y", "Y")):
        late = t >= t[-1] / 2                             # 뒤쪽 절반 = 정상상태로 봄
        v, c = np.polyfit(t[late], d[ax][late], 1)        # 직선 맞춤: 위치 = v·t + c
        duty = d["u" + ax][1]                             # 준 출력 %
        kv = duty / v                                     # 1 mm/s 내는 데 필요한 % → KV
        tau = -c / v                                      # 직선이 0을 지나는 시각 = tau
        print(f"{n}: 정상속도 {v:.3f} mm/s @ {duty:.0f}% → 최고속도 {100 / kv:.2f} mm/s, tau {tau * 1000:.0f} ms"
              f"  →  KV {kv:.2f}, KA {kv * tau:.3f}" + ("   (부호 반대! xy.c에서 이 축 ENC_A/ENC_B 교환)" if v < 0 else ""))
    print("→ xy.c의 KV, KA에 복사.  path.py: VMAX ≤ 최고속도×0.6,  KV×(VMAX + tau×AMAX) < 90")
    sys.exit()

# ===================================================================================
# 윤곽오차 : 각 실제 점에서 경로의 모든 선분까지 거리를 구해 가장 짧은 것
#   선분 a→b, 점 q:  s = ((q−a)·(b−a)) / |b−a|² 를 0~1로 자르고, 가장 가까운 점 = a + s(b−a)
# ===================================================================================
path = np.loadtxt("path.csv", delimiter=",", skiprows=1)
a, b = path[:-1], path[1:]
ab = b - a
L2 = np.maximum((ab ** 2).sum(1), 1e-12)
q = np.column_stack([d["x"], d["y"]])
ce = np.empty(len(q))
for i in range(0, len(q), 256):                           # 256점씩 나눠 계산 (메모리 절약)
    Q = q[i:i + 256, None, :]
    s = np.clip(((Q - a) * ab).sum(2) / L2, 0, 1)
    ce[i:i + 256] = np.sqrt(((a + s[..., None] * ab - Q) ** 2).sum(2)).min(1)
te = np.hypot(d["xr"] - d["x"], d["yr"] - d["y"])         # 추종오차

print(f"윤곽오차  최대 {ce.max() * 1000:.1f} um, RMS {np.sqrt(np.mean(ce ** 2)) * 1000:.1f} um")
print(f"추종오차  최대 {te.max():.3f} mm, RMS {np.sqrt(np.mean(te ** 2)):.3f} mm")
print(f"끝점      ({d['x'][-1]:.3f}, {d['y'][-1]:.3f}), 출력 최대 X {abs(d['ux']).max():.0f}% Y {abs(d['uy']).max():.0f}%"
      + ("   ← 100 %면 포화: VMAX/AMAX 낮추기" if max(abs(d['ux']).max(), abs(d['uy']).max()) >= 100 else ""))

# ---- 그림 1: XY 궤적 ----
plt.figure(figsize=(6, 6))
plt.plot(path[:, 0], path[:, 1], "k--", lw=1, label="목표 경로")
plt.plot(d["x"], d["y"], lw=1.5, label="실제 궤적")
plt.xlabel("X [mm]"); plt.ylabel("Y [mm]"); plt.axis("equal"); plt.grid(alpha=.3); plt.legend()
plt.tight_layout(); plt.savefig("result_xy.png", dpi=150)

# ---- 그림 2: 오차 - 시간 ----
plt.figure(figsize=(9, 4))
plt.plot(t, ce * 1000, label="윤곽오차")
plt.plot(t, te * 1000, alpha=.6, label="추종오차")
plt.xlabel("시간 [s]"); plt.ylabel("오차 [μm]"); plt.grid(alpha=.3); plt.legend()
plt.title(f"윤곽오차 최대 {ce.max() * 1000:.0f} μm, RMS {np.sqrt(np.mean(ce ** 2)) * 1000:.0f} μm")
plt.tight_layout(); plt.savefig("result_err.png", dpi=150)

# ---- 그림 3: 위치 - 시간 (목표 점선, 실제 실선) ----
plt.figure(figsize=(9, 4))
for k, c in (("x", "C0"), ("y", "C3")):
    plt.plot(t, d[k + "r"], "--", color=c, lw=1, label=f"목표 {k.upper()}")
    plt.plot(t, d[k], color=c, label=f"실제 {k.upper()}")
plt.xlabel("시간 [s]"); plt.ylabel("위치 [mm]"); plt.grid(alpha=.3); plt.legend()
plt.tight_layout(); plt.savefig("result_time.png", dpi=150)

# ---- 오차 기록 파일 (제출용) ----
np.savetxt("result_error.csv", np.column_stack([t, ce, te]), delimiter=",", fmt="%.5f",
           header="t,contour_error_mm,tracking_error_mm", comments="")
print("saved result_xy.png, result_err.png, result_time.png, result_error.csv")
