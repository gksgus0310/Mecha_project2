"""traj_dmax.py : traj.py와 똑같은데 감속도를 가속도와 따로 정할 수 있는 버전

  python3 traj_dmax.py path "L50,0" --amax 10 --dmax 40     천천히 출발, 빨리 정지
  python3 traj_dmax.py line 0,0 50,50 --dmax 40              (amax는 traj.py처럼 자동/기본값)

명령과 옵션은 traj.py와 같고 --dmax [mm/s^2]만 더 있다. --dmax를 안 주면 amax와 같아서
traj.py와 바이트 단위로 같은 파일이 나온다. traj.py는 손대지 않고, 사다리꼴 함수만 바꿔 끼운다.

사다리꼴 (가속 a, 감속 d, 길이 L):
  가속 거리 v²/2a + 감속 거리 v²/2d > L 이면 vmax에 못 닿음 → 삼각형, 최고속도 vp = √(2·L·a·d / (a+d))
  가속 시간 vp/a, 감속 시간 vp/d, 등속 시간 (L − vp²/2a − vp²/2d) / vp
  d = a 이면 traj.py의 식과 같아진다.
"""
import math
import sys

import numpy as np

import traj

DMAX = None    # 명령줄 --dmax 값 (None이면 매번 amax와 같게)


def trapezoid(L, vmax, amax):
    """traj.trapezoid 대신 쓰는 함수: 가속은 amax, 감속은 DMAX"""
    if L <= 0:
        return np.zeros(1), np.zeros(1), np.zeros(1)
    d = amax if DMAX is None else DMAX
    if L < vmax ** 2 / (2 * amax) + vmax ** 2 / (2 * d):      # 최고속도에 못 닿음 → 삼각형
        vp = math.sqrt(2 * L * amax * d / (amax + d))
        tc = 0.0
    else:
        vp = vmax
        tc = (L - vp ** 2 / (2 * amax) - vp ** 2 / (2 * d)) / vp
    ta, td = vp / amax, vp / d          # 가속 시간, 감속 시간
    T = ta + td + tc
    t = np.minimum(np.arange(int(math.ceil(T / traj.DT)) + 1) * traj.DT, T)
    s, v, a = np.empty_like(t), np.empty_like(t), np.empty_like(t)
    acc, cru = t < ta, (t >= ta) & (t < ta + tc)
    dec = ~(acc | cru)
    s[acc], v[acc], a[acc] = 0.5 * amax * t[acc] ** 2, amax * t[acc], amax
    s[cru], v[cru], a[cru] = 0.5 * vp * ta + vp * (t[cru] - ta), vp, 0.0
    tr = T - t[dec]                     # 끝까지 남은 시간 (감속은 끝점에서 거꾸로)
    s[dec], v[dec], a[dec] = L - 0.5 * d * tr ** 2, d * tr, -d
    s[-1], v[-1], a[-1] = L, 0.0, 0.0
    return s, v, a


def take_dmax(argv):
    """argv에서 --dmax 값을 빼내고 나머지는 traj.py에 넘긴다"""
    rest, d, i = [], None, 0
    while i < len(argv):
        if argv[i] == "--dmax" and i + 1 < len(argv):
            d, i = float(argv[i + 1]), i + 2
        elif argv[i].startswith("--dmax="):
            d, i = float(argv[i].split("=", 1)[1]), i + 1
        else:
            rest.append(argv[i])
            i += 1
    if d is not None and d <= 0:
        sys.exit("--dmax는 0보다 커야 합니다")
    return d, rest


if __name__ == "__main__":
    DMAX, sys.argv[1:] = take_dmax(sys.argv[1:])
    traj.trapezoid = trapezoid          # traj.make가 이 함수를 쓰게 바꿔 끼움
    if DMAX is not None:
        print(f"  dmax {DMAX:g} mm/s^2 (감속도, traj_dmax.py)")
    traj.main()
