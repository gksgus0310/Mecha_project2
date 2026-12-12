"""ident.py : ident 모드 결과로 모터 특성 추정 → 피드포워드 게인 제안

  sudo ./XY_CONTROL ident 50 2      (두 축에 50 % 개환 입력 2초)
  python3 ident.py <결과.csv>

정상 속도 v [mm/s]가 duty d [%]에서 나오면  KV = d / v,  최고속도 = 100 / KV.
속도 직선을 시간축까지 거꾸로 연장한 절편이 tau → KA = KV * tau.
+duty에서 v가 음수면 gains.conf의 SIGN_<축> 첫 값(엔코더 부호)을 -1로.
최고속도와 tau는 motor.txt에 저장된다. traj.py는 --vmax/--amax를 안 주면 이 값으로 모터가 따라갈 수 있는 속도·가속도를 고른다.
"""
import sys
import numpy as np

from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("Usage: python3 ident.py <ident.csv>")
with open(sys.argv[1], encoding="utf-8") as source:
    source.readline()
    if "zr" in source.readline().strip().split(","):
        from ident_3axis import identify
        try:
            identify(sys.argv[1])
        except (ValueError, OSError) as exc:
            raise SystemExit(str(exc)) from exc
        raise SystemExit(0)

d = np.genfromtxt(sys.argv[1], delimiter=",", names=True, skip_header=1)
t = d["t"]
vmax_out = []
for ax, n in (("x", "X"), ("y", "Y")):
    duty = d["u" + ax][1]
    late = t >= t[-1] * 0.5                      # 후반 절반 = 정상상태
    v, c = np.polyfit(t[late], d[ax][late], 1)   # 위치 = v t + c
    tau = -c / v if v != 0 else float("nan")     # 직선이 0을 지나는 시각
    if duty == 0 or abs(v) < 1e-6:
        print(f"{n}: 움직이지 않음 (duty {duty}) → 배선/전원/엔코더 확인")
        continue
    sign = "OK" if np.sign(v) == np.sign(duty) else "반대! → gains.conf SIGN_" + n + " 엔코더 부호 -1"
    kv = abs(duty / v)
    print(f"{n}: duty {duty:g}% → 정상속도 {v:.3f} mm/s (부호 {sign}), tau ≈ {tau * 1000:.0f} ms")
    print(f"    최고속도 ≈ {100 / kv:.2f} mm/s,  FF_{n}  {kv:.2f}  {kv * max(tau, 0):.3f}   ← gains.conf에 복사")
    vmax_out.append(f"{n} {100 / kv:.3f} {max(tau, 0):.4f}")
if vmax_out:   # traj.py가 속도 경고에 사용
    (Path(__file__).parent / "motor.txt").write_text("\n".join(vmax_out) + "\n")
    print("motor.txt 저장 (traj.py 속도 경고 기준)")
