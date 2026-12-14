"""openloop.py : 오픈루프(open loop) PWM 스텝 응답 분석 — 2단계 1~3번
  python3 openloop.py <out_dir> <ident_50.csv> <ident_100.csv> [ident_30.csv]
- 위치 x(t)에 1차 모델 x = v_ss·(t − τ(1 − e^{−t/τ}))를 최소제곱으로 맞춰 정상속도 v_ss와 시정수 τ를 구한다
  (엔코더가 거칠어 속도 미분보다 위치 맞춤이 정확)
- 확인용: 5샘플 차분 속도가 v_ss의 63.2 %에 처음 닿는 시각 (τ의 정의)
- 최대 속도 = 100 % PWM에서의 v_ss (+ 50 %·30 % 결과로 선형성 확인: v_ss ∝ duty)
"""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
for f in ("NanumGothic", "Noto Sans CJK KR", "Malgun Gothic"):
    try:
        from matplotlib import font_manager
        if any(f in x.name for x in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = f; break
    except Exception:
        pass
plt.rcParams["axes.unicode_minus"] = False


def load(p):
    d = np.genfromtxt(p, delimiter=",", names=True, skip_header=1)
    return d


def fit(t, x):
    best = None
    for tau in np.linspace(0.005, 0.5, 991):
        g = t - tau * (1 - np.exp(-t / tau))
        v = float(np.dot(g, x) / np.dot(g, g))
        e = float(np.sum((x - v * g) ** 2))
        if best is None or e < best[0]:
            best = (e, v, tau)
    return best[1], best[2]


def vel(t, x, w=5):
    v = np.full_like(x, np.nan)
    v[w:] = (x[w:] - x[:-w]) / (t[w:] - t[:-w])
    tc = t.copy(); tc[w:] = (t[w:] + t[:-w]) / 2
    return tc, v


out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
files = sys.argv[2:]
res = {}
for p in files:
    d = load(p)
    t = d["t"]; duty = float(d["ux"][1])
    for ax, n in (("x", "모터1(X)"), ("y", "모터2(Y)")):
        x = d[ax] - d[ax][0]
        m = t <= t[-1]
        vss, tau = fit(t[m], x[m])
        tc, v = vel(t, x)
        i63 = np.where(v >= 0.632 * vss)[0]
        t63 = tc[i63[0]] if len(i63) else np.nan
        res[(duty, ax)] = (vss, tau, t63, t, x, tc, v)

lines = ["# 2단계 1~3번: 오픈루프 PWM 스텝 응답 (HILS, 평가 펌웨어)", "",
         "| PWM | 축 | 정상속도 v_ss [mm/s] | τ (위치 맞춤) [ms] | τ (63.2 % 도달) [ms] | 최고속도 환산 v_ss·100/PWM [mm/s] |",
         "| --- | --- | --- | --- | --- | --- |"]
for (duty, ax), (vss, tau, t63, *_ ) in sorted(res.items()):
    lines.append(f"| {duty:.0f} % | {'모터1(X)' if ax == 'x' else '모터2(Y)'} | {vss:.3f} | {tau * 1000:.0f} | {t63 * 1000:.0f} | {vss * 100 / duty:.2f} |")
lines += ["", "- τ (위치 맞춤): 위치에 1차 모델 x = v_ss·(t − τ(1 − e^(−t/τ)))를 최소제곱으로 맞춘 값 (엔코더 양자화에 강함)",
          "- τ (63.2 % 도달): 5샘플 차분 속도가 v_ss의 63.2 %에 처음 닿은 시각 (차분 창 50 ms만큼 오차 있음)",
          "- 최대 속도 = PWM 100 %의 정상속도. 30·50 % 환산값과 같으면 선형 (마찰·데드밴드 없음)"]
(out / "result.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))

# 1번 그림: 모터1 속도 스텝 응답 (50 %)
duties = sorted({k[0] for k in res})
d1 = 50.0 if 50.0 in duties else duties[0]
vss, tau, t63, t, x, tc, v = res[(d1, "x")]
fig, ax = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
ax[0].plot([-0.3, 0, 0, t[-1]], [0, 0, d1, d1], "k-")   # t < 0: 정지 상태 (Reset 후 PWM 0)
ax[0].set_ylabel("PWM [%]"); ax[0].set_title(f"1번: 모터1 오픈루프 속도 스텝 응답 (PWM 0 → {d1:.0f} %)")
ax[0].set_ylim(-5, 110)
ax[1].plot(np.r_[-0.3:0:0.01], np.zeros(30), ".", ms=3, color="C0")
ax[1].plot(tc, v, ".", ms=3, label="측정 속도 (5샘플 차분)")
tm = np.linspace(0, t[-1], 400)
ax[1].plot(tm, vss * (1 - np.exp(-tm / tau)), "r-", label=f"1차 모델 v_ss {vss:.2f} mm/s, τ {tau * 1000:.0f} ms")
ax[1].axhline(0.632 * vss, color="gray", ls="--", lw=0.8); ax[1].axvline(tau, color="gray", ls="--", lw=0.8)
ax[1].text(tau, 0.632 * vss * 0.5, f" τ = {tau * 1000:.0f} ms", color="gray")
ax[1].set_xlabel("t [s]"); ax[1].set_ylabel("속도 [mm/s]"); ax[1].legend(); ax[1].grid(alpha=0.3)
fig.tight_layout(); fig.savefig(out / "q1_motor1_openloop_step.png", dpi=120)

# 2·3번 그림: 두 모터, 모든 PWM
fig, axs = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
for k, (axn, n) in enumerate((("x", "모터1(X)"), ("y", "모터2(Y)"))):
    for duty in duties:
        vss, tau, t63, t, x, tc, v = res[(duty, axn)]
        l, = axs[k].plot(tc, v, ".", ms=2)
        axs[k].plot(tm := np.linspace(0, t[-1], 300), vss * (1 - np.exp(-tm / tau)), "-", color=l.get_color(),
                    label=f"PWM {duty:.0f} %: v_ss {vss:.2f} mm/s, τ {tau * 1000:.0f} ms")
    axs[k].set_title(f"{n} 오픈루프 스텝 응답"); axs[k].set_xlabel("t [s]"); axs[k].legend(fontsize=8); axs[k].grid(alpha=0.3)
axs[0].set_ylabel("속도 [mm/s]")
fig.tight_layout(); fig.savefig(out / "q2_q3_both_motors.png", dpi=120)
print("figures:", out)
