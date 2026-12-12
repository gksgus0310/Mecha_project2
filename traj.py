"""traj.py : XY 테이블 목표 궤적 생성 (0.01 s 간격, 단위 mm = rev, 피치 1 mm)

결과 파일 (traj/ 폴더):
  <이름>.csv       t, xr, yr, vxr, vyr, axr, ayr   → XY_CONTROL이 10 ms마다 한 줄씩 목표로 사용
  <이름>_path.csv  x, y  (목표 '경로' 자체, 윤곽오차 계산용)

명령 (모든 궤적은 Reset 위치 (0, 0)에서 출발. 첫 점이 (0,0)이 아니면 (0,0)→첫 점 직선을 앞에 붙임):
  python3 traj.py step 50 50                    [Q4] 보간 없음: t=0부터 목표 (50, 50)
  python3 traj.py trap 50                       [Q5] X축만 사다리꼴 속도 프로파일
  python3 traj.py line 0,0 50,50                [Q6] 직선 보간 (보간 전 가감속(ADBI), 두 축 동시 도착)
  python3 traj.py poly 0,0 50,50 0,25           [2단계 예 1] 꺾은선, 꼭짓점마다 정지
  python3 traj.py circle --start 0,0 --center 10,0      [2단계 예 2] 원 (기본 반시계, --cw 시계)
  python3 traj.py velstep 3 3 --time 4          [Q3] 속도 스텝 (vel 모드용)
  python3 traj.py path "L50,50 L0,25"           [현장용] 경로 문자열: 아래 참고
  python3 traj.py curve "20-20*cos(t)" "10*sin(t)" 0 2*pi   [수식 곡선] x(t), y(t), t 범위 (이 예는 타원)

경로 문자열 (현재 위치 (0,0)에서 시작, 공백으로 구분):
  Lx,y        (x, y)까지 직선
  Acx,cy,deg  중심 (cx, cy)로 deg도 원호 (+ 반시계, - 시계). 반지름은 현재 위치에서 자동
  Ccx,cy      중심 (cx, cy)로 한 바퀴 (= Acx,cy,360). C10,0,-1 이면 시계방향 한 바퀴
  S           여기서 한 번 정지
  Fx(t)|y(t)|t0|t1   수식 곡선: x = x(t), y = y(t), t를 t0 → t1로 (좌표는 다른 명령처럼 절대좌표)
              t는 곡선 모양을 정하는 매개변수일 뿐 시간이 아니다. 속도는 다른 경로처럼 사다리꼴로 정해진다.
              곡선 시작점이 현재 위치와 다르면 직선으로 먼저 간다. 곡선 안의 뾰족한 점(첨점)에서는 자동 정지.
              함수: sin cos tan exp log sqrt abs asin acos atan sinh cosh, 상수 pi e, 거듭제곱 ** 또는 ^
  꺾이는 곳(접선 방향이 1° 넘게 바뀌는 곳)에서는 자동으로 정지했다 출발한다. 매끈하게 이어지면 멈추지 않는다.
  예) "C10,0"  원 / "L20,0 A20,10,180 L0,20 A0,10,180"  트랙 모양 / "L50,0 L50,50 L0,50 L0,0"  사각형
      "F20-20*cos(t)|10*sin(t)|0|2*pi"  (0,0)에서 시작하는 타원 (중심 (20,0), 반지름 X 20, Y 10, 반시계)
      "Ft|5*sin(2*pi*t/20)|0|40"         사인파 (진폭 5, 파장 20 mm, x 0 → 40)
      "F10*cos(t)|10*sin(2*t)/2|0|2*pi"   8자 (리사주). 시작점 (10,0)까지는 직선으로 먼저 감
  t 범위에 음수를 쓰려면 괄호: "F...|...|(-pi)|pi"
옵션: --vmax 경로 최고속도 mm/s, --amax 경로 가속도 mm/s^2 (안 주면: 4 / 20, motor.txt가 있으면 모터에 맞춰 자동으로 낮춤),
      --dmax 감속도 mm/s^2 (안 주면 amax와 같음. 예: --amax 10 --dmax 30 → 천천히 출발, 빨리 정지),
      --duration 전체 이동 시간 s (주면 vmax를 자동으로 맞춤, 예: "원을 10초에 그려라"),
      --time (step/velstep 유지 시간), --name 파일 이름, --turns (원 바퀴 수), --motor-vmax (경고 기준, 기본 6.45)

다른 모양은 파이썬에서 Line / Arc를 조합:
  from traj import Line, Arc, make, save
  moves = [[Line((0, 0), (20, 0)), Arc(center=(20, 10), r=10, th0=-pi/2, sweep=pi)]]   # 한 move 안은 멈추지 않음
  save("my_shape", make(moves, vmax=4, amax=20))
"""
import argparse
import math
import re
import sys
from pathlib import Path

import numpy as np

DT = 0.01
OUT = Path(__file__).parent / "traj"


class Line:
    def __init__(self, p0, p1):
        self.p0, self.p1 = np.array(p0, float), np.array(p1, float)
        d = self.p1 - self.p0
        self.length = float(np.hypot(*d))
        self.t = d / self.length if self.length > 0 else np.zeros(2)

    def at(self, s):
        """s: 이 선분 위 거리 → (위치, 단위접선, 곡률벡터)"""
        return self.p0 + self.t * s, self.t, np.zeros(2)

    def dense(self, step=0.05):
        n = max(2, int(math.ceil(self.length / step)) + 1)
        return self.p0 + np.outer(np.linspace(0, self.length, n), self.t)


class Arc:
    """중심 center, 반지름 r, 시작각 th0 [rad], 회전량 sweep [rad] (+ 반시계, - 시계)"""

    def __init__(self, center, r, th0, sweep):
        self.c, self.r, self.th0, self.sweep = np.array(center, float), float(r), float(th0), float(sweep)
        self.length = abs(self.r * self.sweep)
        self.dir = 1.0 if sweep >= 0 else -1.0

    def at(self, s):
        th = self.th0 + self.dir * s / self.r
        radial = np.array([math.cos(th), math.sin(th)])
        tangent = self.dir * np.array([-math.sin(th), math.cos(th)])
        return self.c + self.r * radial, tangent, -radial / self.r   # 곡률벡터: 중심 방향 1/r

    def dense(self, step=0.05):
        n = max(8, int(math.ceil(self.length / step)) + 1)
        th = self.th0 + np.linspace(0, self.sweep, n)
        return self.c + self.r * np.column_stack([np.cos(th), np.sin(th)])


# 수식에서 쓸 수 있는 함수와 상수
_FUNCS = {name: getattr(np, name) for name in
          ("sin", "cos", "tan", "sinh", "cosh", "tanh", "exp", "log", "log10", "sqrt", "abs",
           "sign", "floor", "ceil", "hypot", "minimum", "maximum", "clip", "where")}
_FUNCS.update(pi=math.pi, e=math.e, asin=np.arcsin, acos=np.arccos, atan=np.arctan, atan2=np.arctan2, ln=np.log)


def expr(text):
    """'20*cos(t)' 같은 식 → t 배열을 받아 값 배열을 주는 함수 (^는 거듭제곱 **로 읽음). 함수가 오면 그대로."""
    if callable(text):
        return text
    src = str(text).strip()
    code = compile(src.replace("^", "**"), "<expr>", "eval")

    def f(t):
        t = np.asarray(t, float)
        v = eval(code, {"__builtins__": {}}, dict(_FUNCS, t=t))
        return np.broadcast_to(np.asarray(v, float), t.shape).copy()   # 상수식("0")도 배열로
    f.src = src
    return f


def num(text):
    """'2*pi' 같은 상수식 → float"""
    return float(expr(text)(0.0))


class Curve:
    """수식 곡선 x = fx(t), y = fy(t), t: t0 → t1 (t는 모양을 정하는 매개변수, 시간 아님).
    곡선 위에 점을 0.01 mm 간격 이하로 촘촘히 찍어 '누적 경로 길이 표'를 만든다.
    → 거리 s가 주어지면 표에서 그 위치·접선·곡률을 찾는다 (Line, Arc와 같은 at(s)).
    그래서 t가 고르게 변하지 않는 곡선도 경로 위를 사다리꼴 속도 그대로 간다."""

    def __init__(self, fx, fy, t0, t1, label=""):
        self.fx, self.fy, self.t0, self.t1 = expr(fx), expr(fy), float(t0), float(t1)
        self.label = label or f"F{getattr(self.fx, 'src', 'x(t)')}|{getattr(self.fy, 'src', 'y(t)')}|{t0:g}|{t1:g}"
        u = np.linspace(self.t0, self.t1, 2001)
        rough = float(np.hypot(*np.diff(self._xy(u), axis=0).T).sum())
        n = int(min(200001, max(4001, rough / 0.01 + 1)))      # 점 간격 0.01 mm 이하 (최대 20만 점)
        u = np.linspace(self.t0, self.t1, n)
        p = self._xy(u)
        d1 = np.gradient(p, u, axis=0, edge_order=2)           # dp/dt
        d2 = np.gradient(d1, u, axis=0, edge_order=2)          # d²p/dt²
        sp = np.hypot(d1[:, 0], d1[:, 1])                       # |dp/dt|
        chord = np.hypot(*np.diff(p, axis=0).T)
        self.u, self.p = u, p
        self.s = np.concatenate([[0.0], np.cumsum(chord)])      # 누적 경로 길이 [mm]
        self.length = float(self.s[-1])
        ok = sp > 1e-9 * max(float(sp.max()), 1e-12)            # dp/dt = 0인 점(첨점)은 따로 처리
        cdir = np.diff(p, axis=0) / np.maximum(chord, 1e-15)[:, None]
        tan = np.vstack([cdir, cdir[-1:]])                      # 기본: 이웃 점 방향
        tan[ok] = d1[ok] / sp[ok, None]                         # 단위접선 = (dp/dt) / |dp/dt|
        kap = np.zeros_like(p)                                  # 곡률벡터 = d²p/ds² (중심 방향, 크기 1/반지름)
        good = sp > 1e-3 * max(float(sp.max()), 1e-12)          # dp/dt가 거의 0인 곳(첨점 근처)은 곡률 계산이 불안정
        kap[good] = (d2[good] - (d2[good] * tan[good]).sum(1)[:, None] * tan[good]) / sp[good, None] ** 2
        km = np.hypot(kap[:, 0], kap[:, 1])
        kap *= np.minimum(1.0, 20.0 / np.maximum(km, 1e-12))[:, None]   # 반지름 0.05 mm보다 급한 곳은 0.05 mm로 제한
        self.tan, self.kap = tan, kap
        self.trust = sp > 1e-2 * max(float(sp.max()), 1e-12)    # 최소 반지름 안내에 쓸 점 (첨점 근처 제외)

    def _xy(self, u):
        p = np.column_stack([self.fx(u), self.fy(u)])
        if not np.all(np.isfinite(p)):
            raise SystemExit(f"{self.label}: 식 값이 무한대/NaN이 되는 t가 있음 (t 범위 확인)")
        return p

    def at(self, s):
        s = min(max(float(s), 0.0), self.length)
        col = lambda a: np.array([np.interp(s, self.s, a[:, 0]), np.interp(s, self.s, a[:, 1])])
        tan = col(self.tan)
        n = float(np.hypot(*tan))
        return col(self.p), (tan / n if n > 0 else tan), col(self.kap)

    def dense(self, step=0.05):
        k = max(1, int(step / max(self.length / (len(self.p) - 1), 1e-12)))
        idx = np.unique(np.append(np.arange(0, len(self.p), k), len(self.p) - 1))
        return self.p[idx]

    def min_radius(self):
        km = np.hypot(self.kap[:, 0], self.kap[:, 1])[self.trust]
        k = float(km.max()) if len(km) else 0.0
        return 1.0 / k if k > 0 else math.inf

    def pieces(self, deg=5.0):
        """곡선 안에서 갑자기 꺾이는 점(첨점, 예: 하트 아래 끝)에서 나눈다 → 거기서 정지했다 출발.
        점 간격이 0.01 mm라 매끈한 곡선은 이웃 점 사이 방향 변화가 아주 작다 (반지름 1 mm에서 0.6°)."""
        d = np.diff(self.p, axis=0)
        L = np.hypot(*d.T)
        nz = np.flatnonzero(L > 1e-12)
        if len(nz) < 3:
            return [self]
        dn = d[nz] / L[nz, None]
        cosang = (dn[:-1] * dn[1:]).sum(1)
        cut = [int(nz[i + 1]) for i in np.flatnonzero(cosang < math.cos(math.radians(deg)))]
        if not cut:
            return [self]
        bounds = [0] + cut + [len(self.u) - 1]
        out = []
        for a, b in zip(bounds[:-1], bounds[1:]):
            if b - a >= 2 and self.s[b] - self.s[a] > 1e-6:
                out.append(Curve(self.fx, self.fy, self.u[a], self.u[b], self.label))
        print(f"  {self.label}: 뾰족한 점 {len(cut)}곳에서 정지")
        return out or [self]


def trapezoid(L, vmax, amax, dmax=None):
    """길이 L을 사다리꼴(짧으면 삼각형) 속도로: 0.01 s 샘플의 s, v, a 배열.
    가속도 amax, 감속도 dmax (안 주면 amax와 같음 = 대칭 사다리꼴)"""
    if L <= 0:
        return np.zeros(1), np.zeros(1), np.zeros(1)
    d = amax if dmax is None else dmax
    if L < vmax ** 2 / (2 * amax) + vmax ** 2 / (2 * d):   # 가속 거리 + 감속 거리 > L → 최고속도에 못 닿음 → 삼각형
        vp = math.sqrt(2 * L * amax * d / (amax + d))
        tc = 0.0
    else:
        vp = vmax
        tc = (L - vp ** 2 / (2 * amax) - vp ** 2 / (2 * d)) / vp   # 등속 거리 / 속도
    ta, td = vp / amax, vp / d          # 가속 시간, 감속 시간
    T = ta + td + tc
    t = np.arange(int(math.ceil(T / DT)) + 1) * DT
    t = np.minimum(t, T)
    s, v, a = np.empty_like(t), np.empty_like(t), np.empty_like(t)
    acc, cru = t < ta, (t >= ta) & (t < ta + tc)
    dec = ~(acc | cru)
    s[acc], v[acc], a[acc] = 0.5 * amax * t[acc] ** 2, amax * t[acc], amax
    s[cru], v[cru], a[cru] = 0.5 * vp * ta + vp * (t[cru] - ta), vp, 0.0
    tr = T - t[dec]                     # 끝까지 남은 시간 (감속은 끝점에서 거꾸로)
    s[dec], v[dec], a[dec] = L - 0.5 * d * tr ** 2, d * tr, -d
    s[-1], v[-1], a[-1] = L, 0.0, 0.0
    return s, v, a


def make(moves, vmax=4.0, amax=20.0, start=(0.0, 0.0), dmax=None):
    """moves: [[세그먼트, ...], ...]. move 하나는 사다리꼴 한 번(중간에 안 멈춤), move 사이에서는 정지.
    보간 전 가감속(ADBI): 경로 길이 s(t)를 먼저 사다리꼴로 만들고 s를 x, y로 나눈다."""
    first = moves[0][0]
    p_first = first.p0 if isinstance(first, Line) else first.at(0)[0]
    if np.hypot(*(p_first - np.array(start))) > 1e-9:
        moves = [[Line(start, p_first)]] + list(moves)
    rows, path = [], []
    for m, segs in enumerate(moves):
        L = sum(g.length for g in segs)
        s, v, a = trapezoid(L, vmax, amax, dmax)
        bounds = np.cumsum([0] + [g.length for g in segs])
        for k in range(0 if m == 0 else 1, len(s)):        # 앞 move 끝점과 겹치는 첫 샘플 생략
            i = min(np.searchsorted(bounds, s[k], side="right") - 1, len(segs) - 1)
            p, tan, kap = segs[i].at(s[k] - bounds[i])
            vel = v[k] * tan
            acc = a[k] * tan + v[k] ** 2 * kap
            rows.append([p[0], p[1], vel[0], vel[1], acc[0], acc[1]])
        for g in segs:
            path.append(g.dense())
    rows = np.array(rows)
    t = np.arange(len(rows)) * DT
    return np.column_stack([t, rows]), np.vstack(path)


def parse_path(text, start=(0.0, 0.0)):
    """경로 문자열 → moves (꺾이는 곳마다 새 move)"""
    p = np.array(start, float)
    segs, moves = [], []

    def flush():
        if segs:
            moves.append(list(segs))
            segs.clear()

    # F 토큰은 식 안에 공백이 있어도 한 토큰으로 (F x | y | t0 | t1)
    for tok in re.findall(r"[Ff][^|]*\|[^|]*\|[^|]*\|\s*\S+|\S+", text.replace(";", " ")):
        cmd = tok[0].upper()
        if cmd == "S":
            flush()
            continue
        if cmd == "F":
            parts = tok[1:].split("|")
            if len(parts) != 4:
                raise SystemExit(f"수식 곡선은 Fx(t)|y(t)|t0|t1 형식: {tok}")
            curve = Curve(parts[0], parts[1], num(parts[2]), num(parts[3]), label=tok.replace(" ", ""))
            gs = curve.pieces()
            start = curve.at(0)[0]
            if np.hypot(*(start - p)) > 1e-6:      # 곡선 시작점까지 직선으로 먼저
                print(f"  곡선 시작점 ({start[0]:.3f}, {start[1]:.3f})까지 직선으로 먼저 이동")
                gs = [Line(p, start)] + gs
        else:
            nums = [float(v) for v in tok[1:].split(",") if v]
            if cmd == "L":
                gs = [Line(p, nums[:2])]
            elif cmd in ("A", "C"):
                c = np.array(nums[:2])
                deg = nums[2] if cmd == "A" else 360.0 * (nums[2] if len(nums) > 2 else 1.0)
                r = float(np.hypot(*(p - c)))
                gs = [Arc(c, r, math.atan2(*(p - c)[::-1]), math.radians(deg))]
            else:
                raise SystemExit(f"unknown token {tok}")
        for g in gs:
            if g.length < 1e-9:
                continue
            if segs:   # 접선이 꺾이면 정지
                t_prev = segs[-1].at(segs[-1].length)[1]
                t_new = g.at(0)[1]
                if np.dot(t_prev, t_new) < math.cos(math.radians(1)):
                    flush()
            segs.append(g)
            p = g.at(g.length)[0]
    flush()
    return moves


def curvature_note(moves, vmax):
    """가장 급한 곡선의 반지름과 그때의 구심가속도 v²/r (원호·수식 곡선)"""
    r = min([g.r for m in moves for g in m if isinstance(g, Arc)] +
            [g.min_radius() for m in moves for g in m if isinstance(g, Curve)] + [math.inf])
    if math.isinf(r):
        return ""
    return f"(min radius {r:.2f} mm, centripetal a {vmax ** 2 / r:.2f} mm/s^2 at vmax) "


def make_for_duration(moves, duration, amax, dmax=None):
    """전체 시간이 duration이 되도록 vmax를 이분법으로 찾는다"""
    lo, hi = 1e-3, 100.0
    for _ in range(60):
        mid = (lo + hi) / 2
        T = make(moves, mid, amax, dmax=dmax)[0][-1, 0]
        lo, hi = (mid, hi) if T > duration else (lo, mid)
    data = make(moves, hi, amax, dmax=dmax)
    if abs(data[0][-1, 0] - duration) > 0.05:
        print(f"  NOTE: {duration} s not reachable with amax {amax}; got {data[0][-1, 0]:.2f} s (raise --amax)")
    return data, hi


def motor_info():
    """ident.py가 남긴 motor.txt: (두 축 중 느린 최고속도, 큰 tau). 없으면 None"""
    f = Path(__file__).parent / "motor.txt"
    if not f.exists():
        return None
    rows = [line.split() for line in f.read_text().splitlines() if line.strip()]
    vm = min(float(r[1]) for r in rows)
    tau = max((float(r[2]) for r in rows if len(r) > 2), default=0.0)
    return vm, tau


def auto_limits(info):
    """모터가 따라갈 수 있는 경로 속도·가속도: 출력 KV*(v + tau*a) <= 90 %, 속도는 최고속도의 60 %"""
    vmax, amax = 4.0, 20.0
    if info:
        vm, tau = info
        vmax = min(vmax, 0.6 * vm)
        if tau > 0:
            amax = min(amax, max(2.0, (0.9 * vm - vmax) / tau))
    return vmax, amax


def save(name, data, info=""):
    traj, path = data
    OUT.mkdir(exist_ok=True)
    f = OUT / f"{name}.csv"
    np.savetxt(f, traj, delimiter=",", fmt="%.5f", header="t,xr,yr,vxr,vyr,axr,ayr", comments="")
    if path is not None:
        np.savetxt(OUT / f"{name}_path.csv", path, delimiter=",", fmt="%.5f", header="x,y", comments="")
    vx, vy = np.abs(traj[:, 3]).max(), np.abs(traj[:, 4]).max()
    print(f"{f}  ({len(traj)} rows, {traj[-1, 0]:.2f} s) {info}")
    print(f"  end ({traj[-1, 1]:.3f}, {traj[-1, 2]:.3f}) mm, peak axis speed X {vx:.2f} Y {vy:.2f} mm/s")
    return f, vx, vy


def pt(text):
    x, y = text.split(",")
    return float(x), float(y)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["step", "trap", "line", "poly", "circle", "velstep", "path", "curve"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--vmax", type=float, default=None)
    ap.add_argument("--amax", type=float, default=None)
    ap.add_argument("--dmax", type=float, default=None)
    ap.add_argument("--time", type=float, default=None)
    ap.add_argument("--name", default=None)
    ap.add_argument("--start", default="0,0")
    ap.add_argument("--center", default="10,0")
    ap.add_argument("--turns", type=float, default=1.0)
    ap.add_argument("--cw", action="store_true")
    ap.add_argument("--motor-vmax", type=float, default=None)
    ap.add_argument("--duration", type=float, default=None)
    o = ap.parse_args()
    info = ""
    minfo = motor_info()
    av, aa = auto_limits(minfo)
    if o.vmax is None:
        o.vmax = av
    if o.amax is None:
        o.amax = aa
    print(f"  vmax {o.vmax:.2f} mm/s, amax {o.amax:.1f} mm/s^2" + (" (motor.txt 기준 자동)" if minfo else " (기본값)")
          + (f", dmax {o.dmax:.1f} mm/s^2" if o.dmax else ""))

    def build(moves, start=(0.0, 0.0)):
        nonlocal info
        if o.duration:
            data, v = make_for_duration(moves, o.duration, o.amax, o.dmax)
            info += f"(vmax set to {v:.3f} mm/s for {o.duration} s) "
            return data
        return make(moves, o.vmax, o.amax, start=start, dmax=o.dmax)

    if o.kind == "step":
        X, Y = float(o.args[0]), float(o.args[1])
        T = o.time if o.time else max(abs(X), abs(Y)) / 5.0 + 3.0     # 최고속도 근처로 가는 시간 + 정착
        n = int(round(T / DT)) + 1
        traj = np.zeros((n, 7))
        traj[:, 0] = np.arange(n) * DT
        traj[:, 1], traj[:, 2] = X, Y
        data = (traj, Line((0, 0), (X, Y)).dense())
        name = o.name or f"step_{X:g}_{Y:g}"
        info = "(step: no interpolation)"
    elif o.kind == "velstep":
        VX, VY = float(o.args[0]), float(o.args[1])
        T = o.time or 4.0
        n = int(round(T / DT)) + 1
        t = np.arange(n) * DT
        traj = np.column_stack([t, VX * t, VY * t, np.full(n, VX), np.full(n, VY), np.zeros(n), np.zeros(n)])
        data = (traj, None)
        name = o.name or f"velstep_{VX:g}_{VY:g}"
    elif o.kind == "trap":
        X = float(o.args[0])
        data = build([[Line((0, 0), (X, 0))]])
        name = o.name or f"trap_x{X:g}"
    elif o.kind in ("line", "poly"):
        pts = [pt(a) for a in o.args]
        if len(pts) == 1:
            pts = [(0.0, 0.0)] + pts
        moves = [[Line(pts[i], pts[i + 1])] for i in range(len(pts) - 1)]
        data = build(moves)
        name = o.name or (o.kind + "_" + "_".join(f"{x:g}-{y:g}" for x, y in pts))
    elif o.kind in ("path", "curve"):
        if o.kind == "curve":
            if len(o.args) < 2:
                raise SystemExit('예: python3 traj.py curve "20-20*cos(t)" "10*sin(t)" 0 2*pi')
            t0, t1 = (o.args[2] if len(o.args) > 2 else "0"), (o.args[3] if len(o.args) > 3 else "2*pi")
            text = f"F{o.args[0]}|{o.args[1]}|{t0}|{t1}"
        else:
            text = " ".join(o.args)
        moves = parse_path(text)
        data = build(moves)
        info += curvature_note(moves, o.vmax)
        name = o.name or o.kind + "_" + re.sub(r"[^0-9A-Za-z.-]+", "_", text.replace(",", "-")).strip("_")[:60]
    else:  # circle
        s0, c = np.array(pt(o.start)), np.array(pt(o.center))
        r = float(np.hypot(*(s0 - c)))
        th0 = math.atan2(*(s0 - c)[::-1])
        sweep = 2 * math.pi * o.turns * (-1 if o.cw else 1)
        data = build([[Arc(c, r, th0, sweep)]])
        name = o.name or f"circle_c{c[0]:g}-{c[1]:g}_r{r:g}{'_cw' if o.cw else ''}"
        info = f"(r {r:g} mm, centripetal a {o.vmax ** 2 / r:.2f} mm/s^2)"

    _, vx, vy = save(name, data, info)
    mv, tau, src = (o.motor_vmax, 0.0, "option") if o.motor_vmax else ((*minfo, "motor.txt") if minfo else (6.45, 0.0, "default"))
    if max(vx, vy) > 0.8 * mv:
        print(f"  WARNING: axis speed > 80% of motor max {mv:.2f} mm/s ({src}) -> PWM saturation likely, lower --vmax")
    if tau > 0:
        ax = np.abs(data[0][:, 5:7]).max()
        need = (max(vx, vy) + tau * ax) / mv * 100
        if need > 95:
            print(f"  WARNING: needs about {need:.0f}% PWM (speed + tau*accel) -> saturation, lower --vmax/--amax or longer --duration")


if __name__ == "__main__":
    sys.exit(main())
