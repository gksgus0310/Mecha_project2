"""make_answer.py : run_all.sh 결과로 1단계 답안지(docx)를 자동으로 채운다.

  python3 make_answer.py                       results/ (HILS 결과) → 1단계_답안지_자동.docx
  python3 make_answer.py results_sim           시뮬레이션 미리보기 (맨 위에 '제출용 아님' 표시)
  python3 make_answer.py results --names "한현, 조원2, 조원3"

- 1번: gains.conf의 POS_X / POS_Y 값을 적는다 (자동 튜닝 결과를 먼저 거기에 넣을 것).
- 2~7번: 각 문제 폴더의 PNG와 지표 한 줄을 문제 아래에 넣는다. 해석 문장은 직접 덧붙인다.
필요: pip install python-docx  (Pi: pip install python-docx --break-system-packages)
"""
import re
import sys
from pathlib import Path

import numpy as np
from docx import Document
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from plot_xy import contour_error, read_result, step_metrics  # noqa: E402

args = [a for a in sys.argv[1:]]
names = None
if "--names" in args:
    i = args.index("--names")
    names = args[i + 1]
    del args[i:i + 2]
res = HERE / (args[0] if args else "results")
is_sim = "sim" in res.name
template = HERE / "answer_template.docx"
out = HERE / ("1단계_답안지_시뮬레이션_미리보기.docx" if is_sim else "1단계_답안지_자동.docx")

doc = Document(template)
paras = doc.paragraphs


def find(prefix):
    for p in paras:
        if p.text.strip().startswith(prefix):
            return p
    raise SystemExit(f"template paragraph '{prefix}' not found")


def add_after(anchor, text=None, image=None, width=6.0, color=None, bold=False):
    """anchor 문단 바로 뒤에 새 문단을 만들고 그 문단을 돌려준다 (차례로 이어 붙이기용)"""
    new = doc.add_paragraph()
    anchor._p.addnext(new._p)
    if text:
        r = new.add_run(text)
        r.font.size = Pt(10)
        r.bold = bold
        if color:
            r.font.color.rgb = RGBColor(*color)
    if image:
        new.add_run().add_picture(str(image), width=Inches(width))
    return new


def result_csv(folder):
    fs = sorted((res / folder).glob("20*.csv"))
    return fs[-1] if fs else None


def png(folder, kind):
    f = res / folder / f"{folder}_{kind}.png"
    return f if f.exists() else None


def gains():
    g = {}
    for line in (HERE / "gains.conf").read_text(encoding="utf-8").splitlines():
        m = re.match(r"(POS_[XY])\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", line)
        if m:
            g[m.group(1)] = tuple(float(v) for v in m.groups()[1:])
    return g


def fmt(m):
    return f"상승시간 {m['rise_s']:.2f} s, 정착시간(±2%) {m['settle_s']:.2f} s, 오버슈트 {m['overshoot_%']:.2f} %, 정상오차 {m['final_err']:.3f}"


missing = []
if is_sim:
    add_after(find("메카트로닉스 2차"), "※ 시뮬레이션 미리보기 (강의 슬라이드 모터 모델). 제출용 아님: HILS 결과로 다시 만들 것",
              color=(200, 0, 0), bold=True)
if names:
    p = find("이름")
    p.add_run(" " + names)

# 1. gains
g = gains()
a = find("1.")
if "POS_X" in g and "POS_Y" in g:
    x, y = g["POS_X"], g["POS_Y"]
    a = add_after(a, f"모터 1 (X):  P = {x[0]:g},  I = {x[1]:g},  D = {x[2]:g}")
    add_after(a, f"모터 2 (Y):  P = {y[0]:g},  I = {y[1]:g},  D = {y[2]:g}")
else:
    missing.append("1 (gains.conf POS_X/POS_Y)")

# 2. position step
a = find("2.")
f = result_csv("Q2_position_step")
if f:
    d, _, _ = read_result(f)
    tgt = d["xr"][0]
    a = add_after(a, f"목표 {tgt:g} rev step, 두 모터 동시 위치제어. 아래 칸은 두 응답의 차이 (모터1 − 모터2).")
    a = add_after(a, image=png("Q2_position_step", "time"))
    a = add_after(a, "모터 1: " + fmt(step_metrics(d["t"], d["x"], tgt)))
    a = add_after(a, "모터 2: " + fmt(step_metrics(d["t"], d["y"], d["yr"][0])))
    add_after(a, f"응답 차이 최대 |모터1 − 모터2| = {np.abs(d['x'] - d['y']).max():.3f} rev")
else:
    missing.append("2")

# 3. velocity step
a = find("3.")
f = result_csv("Q3_velocity_step")
if f:
    d, _, meta = read_result(f)
    on = d["vxr"] != 0
    vt = d["vxr"][on][0]
    t_on = d["t"][on]
    win = re.search(r"VEL_WIN (\d+)", meta).group(1)
    a = add_after(a, f"목표 {vt:g} rev/s 속도 스텝 (속도 PI 제어, 측정속도 = {win}샘플 위치차). 아래 칸은 두 응답의 차이.")
    a = add_after(a, image=png("Q3_velocity_step", "time"))
    for k, n in (("vx", "모터 1"), ("vy", "모터 2")):
        m = step_metrics(t_on, d[k][on], vt)
        a = add_after(a, f"{n}: 상승시간 {m['rise_s']:.2f} s, 오버슈트 {m['overshoot_%']:.1f} %, 마지막 0.5 s 평균 오차 {m['final_err']:.3f} rev/s")
    late = on & (d["t"] > t_on[0] + 1.0)
    add_after(a, f"정상구간 속도 차이 평균 |v1 − v2| = {np.mean(np.abs(d['vx'][late] - d['vy'][late])):.3f} rev/s")
else:
    missing.append("3")

# 4. step XY
a = find("4.")
f = result_csv("Q4_step_no_interp")
if f:
    d, _, _ = read_result(f)
    path = np.array([[0, 0], [d["xr"][0], d["yr"][0]]])
    ce = contour_error(d["x"], d["y"], path)
    a = add_after(a, image=png("Q4_step_no_interp", "xy"), width=4.5)
    msg = f"목표 직선에서 최대 {ce.max():.3f} mm 벗어남. "
    if ce.max() > 0.2:
        msg += "두 축이 각자 step 응답을 하므로 축마다 속도·도착 시간이 달라 직선이 되지 않는다."
    else:
        msg += "이번 측정에서는 두 축 응답이 거의 같아 직선에 가깝다 (축 특성이 다르면 휘어진다)."
    add_after(a, msg)
else:
    missing.append("4")

# 5. trapezoid
a = find("5.")
f = result_csv("Q5_trapezoid_x")
if f:
    d, _, _ = read_result(f)
    vmax = np.abs(d["vxr"]).max()
    acc = np.abs(np.diff(d["vxr"])).max() / 0.01
    a = add_after(a, f"사다리꼴 속도 프로파일: 최고속도 {vmax:g} mm/s, 가속도 {acc:.0f} mm/s². 0.01 s마다 목표위치 갱신.")
    a = add_after(a, image=png("Q5_trapezoid_x", "time"))
    a = add_after(a, image=png("Q5_trapezoid_x", "vel"))
    add_after(a, f"최대 추종오차 {np.abs(d['xr'] - d['x']).max():.3f} mm, 최종 위치 {d['x'][-1]:.3f} mm")
else:
    missing.append("5")

# 6, 7. linear interpolation
f = result_csv("Q6_Q7_linear_interp")
if f:
    d, _, _ = read_result(f)
    a = add_after(find("6."), "직선 보간 (보간 전 가감속, ADBI): 경로 길이 s(t)를 사다리꼴로 만든 뒤 x = s·cos45°, y = s·sin45°로 나누어 두 축이 동시에 출발·도착.")
    add_after(a, image=png("Q6_Q7_linear_interp", "xy"), width=4.5)
    cfile = res / "Q6_Q7_linear_interp" / "Q6_Q7_linear_interp_contour.csv"
    ce = np.loadtxt(cfile, delimiter=",", skiprows=1)[:, 1]
    a = add_after(find("7."), image=png("Q6_Q7_linear_interp", "contour"))
    add_after(a, f"윤곽오차 = 실제 위치에서 목표 직선까지의 최단거리. 최대 {ce.max() * 1000:.1f} µm, RMS {np.sqrt(np.mean(ce ** 2)) * 1000:.1f} µm (엔코더 1 count = 4.6 µm)")
else:
    missing += ["6", "7"]

doc.save(out)
print(f"saved {out}")
if missing:
    print("missing:", ", ".join(missing))
