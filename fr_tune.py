"""fr_tune.py : 주파수 응답으로 위치 루프를 재고, 위상 여유 기준으로 P/D 게인을 설계한다 (추가 비교용)

공지 (12/13): 주 답안은 1차 방법(자동 튜너)의 기본 PID. 주파수 응답 튜닝은 그 결과와 비교해서 추가로 낸다.

  python3 fr_tune.py gen                     사인파 목표 궤적 traj/fr_<f>Hz.csv 생성 (여러 주파수)
  (XY_CONTROL pos 로 각 궤적 실행 — P만, I = D = 0 인 게인으로)
  python3 fr_tune.py analyze <결과.csv ...>  폐루프 T(jw) → 개루프 L = T/(1-T) → 플랜트 G = L/P
                                             → 모델 K e^{-jw Td} / (jw (1 + jw tau)) 맞춤 → 게인 설계, Bode 그림

[원리]
- 축마다 위치 목표 xr = A sin(wt)를 주고, 정상상태에서 실제 위치 x와 목표의 진폭비·위상차를 잰다: T(jw) = X / Xr.
- 측정할 때 제어기가 P뿐이면 L = P·G 이므로 G = T / ((1 - T)·P). 이 G에는 모터 + 10 ms 샘플링·계산 지연이 다 들어 있다.
- 새 제어기 C(jw)로 바꾸면 L_new = C(jw)·G(jw). 크기 1이 되는 주파수(교차주파수 wc)에서 위상이 -180°보다
  얼마나 위인지가 위상 여유(PM). PM이 클수록 오버슈트가 작고, wc가 클수록 빨리 따라간다.
- 우리 D항은 (목표속도 - 측정속도)에 곱하고 측정속도는 1차 저역필터(α 0.2)를 거친다 → 이산시간 그대로 계산.
"""
import sys
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
DT = 0.01
ALPHA = 0.2                       # XY_CONTROL D항 속도 필터 (gains.conf D_ALPHA)
FREQS = [0.3, 0.6, 1.0, 1.5, 2.0, 3.0, 4.5]   # [Hz]  교차주파수(약 1~2 Hz) 주변을 촘촘히
VPK = 2.0                         # 사인파 최대 속도 [mm/s] (모터 최고속도보다 충분히 작게: 포화 없이 선형 영역)
AMAX = 1.0                        # 진폭 상한 [mm]


# ---------------------------------------------------------------- 궤적 생성
def gen():
    out = HERE / "traj"
    out.mkdir(exist_ok=True)
    for f in FREQS:
        w = 2 * math.pi * f
        A = min(AMAX, VPK / w)
        T = max(4.0, 6.0 / f)                         # 최소 6주기 (앞 1주기는 과도로 버림)
        t = np.arange(0, round(T / DT) + 1) * DT
        x = A * np.sin(w * t)
        v = A * w * np.cos(w * t)
        a = -A * w * w * np.sin(w * t)
        tr = np.column_stack([t, x, x, v, v, a, a])    # X, Y 같은 목표 (두 축 동시에 측정)
        name = out / f"fr_{f:g}Hz.csv"
        np.savetxt(name, tr, delimiter=",", fmt="%.6f", header="t,xr,yr,vxr,vyr,axr,ayr", comments="")
        print(f"{name.name}: A {A:.3f} mm, {T:.1f} s")


# ---------------------------------------------------------------- 측정 분석
def read(path):
    with open(path) as fh:
        meta = fh.readline()
    d = np.genfromtxt(path, delimiter=",", names=True, skip_header=1)
    return d, meta


def phasor(t, s, w):
    """s(t) ≈ a cos wt + b sin wt + c  →  복소 진폭 a - jb"""
    M = np.column_stack([np.cos(w * t), np.sin(w * t), np.ones_like(t)])
    a, b, _ = np.linalg.lstsq(M, s, rcond=None)[0]
    return a - 1j * b


def measure(files):
    rows = []      # (f, axis, T, P)
    for p in files:
        d, meta = read(p)
        f = float(Path(p).name.split("fr_")[1].split("Hz")[0])
        w = 2 * math.pi * f
        import re
        g = re.search(r"P/I/D X ([\d.e+-]+) ([\d.e+-]+) ([\d.e+-]+) Y ([\d.e+-]+) ([\d.e+-]+) ([\d.e+-]+)", meta)
        PX, IX, DX, PY, IY, DY = map(float, g.groups())
        if IX or DX or IY or DY:
            print(f"경고: {Path(p).name}는 I/D가 0이 아님. 측정은 P만으로 해야 G = L/P가 맞다.")
        t = d["t"]
        tend = t[~np.isnan(d["xr"])][-1] if "xr" in d.dtype.names else t[-1]
        traj_T = float(np.max(t[np.abs(d["vxr"]) > 0])) if np.any(np.abs(d["vxr"]) > 0) else t[-1]
        m = (t >= 1.0 / f) & (t <= traj_T)             # 첫 주기(과도)와 끝 정지 구간 제외
        for ax, P in (("x", PX), ("y", PY)):
            Xr = phasor(t[m], d[ax + "r"][m], w)
            X = phasor(t[m], d[ax][m], w)
            rows.append((f, ax.upper(), X / Xr, P))
    return rows


def model(w, K, tau, Td):
    s = 1j * w
    return K * np.exp(-s * Td) / (s * (1 + s * tau))


def fit(ws, G):
    """K, tau, Td 격자 탐색 (scipy 없이): 로그 크기 + 위상 오차 최소"""
    best = None
    for tau in np.linspace(0.005, 0.6, 120):
        for Td in np.linspace(0.0, 0.06, 61):
            base = model(ws, 1.0, tau, Td)
            K = math.exp(np.mean(np.log(np.abs(G)) - np.log(np.abs(base))))
            r = np.log(G / (K * base))                 # 복소 로그: 실부 = 크기비, 허부 = 위상차
            r = r.real ** 2 + ((r.imag + np.pi) % (2 * np.pi) - np.pi) ** 2
            e = float(np.sum(r))
            if best is None or e < best[0]:
                best = (e, K, tau, Td)
    return best[1:]


# ---------------------------------------------------------------- 설계
def ctrl(w, P, D):
    """XY_CONTROL 피드백 경로 그대로 (이산): P + D·(후진차분)·(1차 필터)"""
    z = np.exp(1j * w * DT)
    deriv = (1 - 1 / z) / DT
    filt = ALPHA / (1 - (1 - ALPHA) / z)
    return P + D * deriv * filt


def margins(w, L):
    mag = np.abs(L)
    ph = np.unwrap(np.angle(L))
    i = np.where((mag[:-1] >= 1) & (mag[1:] < 1))[0]
    if len(i) == 0:
        return float("nan"), float("nan"), float("nan")
    i = i[0]
    wc = w[i]
    pm = math.degrees(ph[i]) + 180
    j = np.where((ph[:-1] > -np.pi) & (ph[1:] <= -np.pi))[0]
    gm = -20 * math.log10(mag[j[0]]) if len(j) else float("inf")
    return wc, pm, gm


def design(K, tau, Td, P0, pm_min=55.0, gm_min=8.0, dmax=30.0):
    w = np.logspace(-1, math.log10(math.pi / DT * 0.99), 1500)
    G = model(w, K, tau, Td)
    res = {}
    wc0, pm0, gm0 = margins(w, ctrl(w, P0, 0) * G)
    res["base"] = (P0, 0.0, wc0, pm0, gm0)
    # P만: PM ≥ pm_min 인 가장 큰 P
    bestP = None
    for P in np.linspace(10, 3000, 600):
        wc, pm, gm = margins(w, ctrl(w, P, 0) * G)
        if pm >= pm_min and gm >= gm_min:
            bestP = (P, 0.0, wc, pm, gm)
    res["P"] = bestP
    # PD: PM ≥ pm_min, GM ≥ gm_min 에서 P가 가장 큰 조합 (P가 클수록 등속 추종 지연 v/(K·P)가 작다)
    bestPD = None
    for D in np.linspace(0, dmax, 31):
        for P in np.linspace(50, 3000, 300):
            wc, pm, gm = margins(w, ctrl(w, P, D) * G)
            if pm >= pm_min and gm >= gm_min and (bestPD is None or P > bestPD[0]):
                bestPD = (P, D, wc, pm, gm)
    res["PD"] = bestPD
    return res


def analyze(files):
    rows = measure(files)
    out = {}
    print("주파수 응답 (폐루프 T = X/Xr, P만)")
    for ax in ("X", "Y"):
        r = sorted([x for x in rows if x[1] == ax])
        f = np.array([x[0] for x in r]); T = np.array([x[2] for x in r]); P0 = r[0][3]
        ws = 2 * np.pi * f
        L = T / (1 - T)
        G = L / P0
        for fi, Ti, Li in zip(f, T, L):
            print(f"  {ax} {fi:4.1f} Hz  |T| {abs(Ti):.3f} ∠{math.degrees(np.angle(Ti)):7.1f}°   "
                  f"|L| {abs(Li):6.2f} ∠{math.degrees(np.angle(Li)):7.1f}°")
        K, tau, Td = fit(ws, G)
        print(f"  {ax} 모델: K {K:.4f} mm/s per %  (최고속도 {100 * K:.2f} mm/s), tau {tau * 1000:.0f} ms, 지연 Td {Td * 1000:.1f} ms")
        res = design(K, tau, Td, P0)
        for k, v in res.items():
            if v:
                P, D, wc, pm, gm = v
                print(f"    {k:4s}: P {P:7.1f} D {D:5.1f} → wc {wc:5.1f} rad/s ({wc / 2 / math.pi:4.2f} Hz), PM {pm:5.1f}°, GM {gm:5.1f} dB, "
                      f"등속 2 mm/s 지연 {2 / (K * P) * 1000:5.0f} μm")
        out[ax] = dict(f=f, T=T, L=L, G=G, K=K, tau=tau, Td=Td, P0=P0, res=res)
    try:
        bode(out)
    except Exception as e:                                   # 그림 실패해도 숫자는 남긴다
        print("그림 실패:", e)
    best = {ax: out[ax]["res"]["PD"] for ax in out}
    print("\n추천 (PD, PM ≥ 55°, GM ≥ 8 dB):")
    print(f"POS_X           {best['X'][0]:.1f}  0  {best['X'][1]:.1f}")
    print(f"POS_Y           {best['Y'][0]:.1f}  0  {best['Y'][1]:.1f}")
    return out


def bode(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    w = np.logspace(0, math.log10(math.pi / DT * 0.99), 800)
    fig, ax = plt.subplots(2, 2, figsize=(11, 7), sharex=True)
    for c, a in enumerate(("X", "Y")):
        o = out[a]
        G = model(w, o["K"], o["tau"], o["Td"])
        for k, sty in (("base", "-"), ("PD", "--")):
            P, D = o["res"][k][0], o["res"][k][1]
            L = ctrl(w, P, D) * G
            ax[0, c].semilogx(w, 20 * np.log10(np.abs(L)), sty, label=f"{k}: P {P:.0f} D {D:.1f}")
            ax[1, c].semilogx(w, np.degrees(np.unwrap(np.angle(L))), sty)
        wm = 2 * np.pi * o["f"]
        ax[0, c].semilogx(wm, 20 * np.log10(np.abs(o["L"])), "ko", label="measured L (base)")
        ax[1, c].semilogx(wm, np.degrees(np.unwrap(np.angle(o["L"]))), "ko")
        ax[0, c].axhline(0, color="gray", lw=0.8); ax[1, c].axhline(-180, color="gray", lw=0.8)
        ax[0, c].set_title(f"{a} axis open loop L(jw)"); ax[0, c].legend(fontsize=8)
        ax[1, c].set_xlabel("w [rad/s]")
    ax[0, 0].set_ylabel("|L| [dB]"); ax[1, 0].set_ylabel("phase [deg]")
    fig.tight_layout()
    fig.savefig(HERE / "fr_bode.png", dpi=120)
    print("그림: fr_bode.png")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "gen":
        gen()
    elif len(sys.argv) >= 3 and sys.argv[1] == "analyze":
        analyze(sys.argv[2:])
    else:
        print(__doc__)
