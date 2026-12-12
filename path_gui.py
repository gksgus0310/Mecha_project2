"""path_gui.py : 경로를 GUI로 하나씩 이어 붙이면서 바로 그림으로 확인하는 프로그램 (traj.py 그대로 사용)

  python3 path_gui.py          (노트북에서 실행 권장. 라파에서는 sudo apt install python3-tk 필요)

화면
  가운데: 목표 경로 (구간마다 색, 화살표 = 진행 방향, 빨간 x = 정지하는 곳) + 아래 칸에 속도-시간
  오른쪽: 구간 종류(직선 / 원·원호 / 타원 / 사인파 / 수식 / 정지)를 고르고 값을 넣으면
          점선으로 바로 미리 보여 준다. [추가] (또는 Enter)를 누르면 경로에 붙는다.
  그래프를 클릭하면 그 좌표(0.5 mm 단위)가 값 칸에 들어간다 (직선 끝점, 원·타원 중심, 사인파 방향).

결과
  [궤적 저장]  traj/<이름>.csv, traj/<이름>_path.csv  → sudo ./XY_CONTROL pos traj/<이름>.csv
  경로 문자열  traj.py path "..." 와 똑같다. 복사해서 라파에서 traj.py로 만들어도 같은 궤적이 나온다.

구간 정의 (시작점은 항상 앞 구간의 끝점, 첫 구간은 (0, 0))
  직선    끝점 (x, y). '상대좌표'를 켜면 지금 위치에서 (dx, dy)만큼
  원·원호 중심 (cx, cy)와 회전 각도. 반지름은 지금 위치~중심 거리. 360 = 한 바퀴, + 반시계 / − 시계
  타원    중심, x 반지름 a, y 반지름 b, 회전 각도. 지금 위치가 타원 위가 아니면 그 방향의 타원 위 점까지 직선으로 먼저
  사인파  지금 위치에서 진행 방향으로 '진행 거리'만큼, 옆으로 진폭 A, 파장 λ로 흔들림
  수식    x(t), y(t), t 범위 (절대좌표, traj.py의 F와 같음)
  정지    그 자리에서 한 번 멈춤 (매끈하게 이어지는 곳에서도)
"""
import contextlib
import io
import math
import re
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import numpy as np

import traj

for _f in ["Malgun Gothic", "NanumGothic", "AppleGothic", "Noto Sans CJK KR"]:   # 한글 글꼴(있으면)
    if any(_f == x.name for x in matplotlib.font_manager.fontManager.ttflist):
        matplotlib.rcParams["font.family"] = _f
        break
matplotlib.rcParams["axes.unicode_minus"] = False

# 구간 종류 → 값 칸 (이름, 설명, 기본값)
KINDS = {
    "직선": [("x", "끝점 x [mm]", "50"), ("y", "끝점 y [mm]", "0")],
    "원·원호": [("cx", "중심 x [mm]", "10"), ("cy", "중심 y [mm]", "0"),
              ("deg", "회전 각도 [°] (+반시계, −시계)", "360")],
    "타원": [("cx", "중심 x [mm]", "20"), ("cy", "중심 y [mm]", "0"), ("a", "x 반지름 a [mm]", "20"),
           ("b", "y 반지름 b [mm]", "10"), ("deg", "회전 각도 [°] (+반시계, −시계)", "360")],
    "사인파": [("A", "진폭 A [mm]", "5"), ("lam", "파장 λ [mm]", "20"), ("len", "진행 거리 [mm]", "40"),
            ("ang", "진행 방향 [°] (0 = +x, 90 = +y)", "0")],
    "수식": [("fx", "x(t) =", "20-20*cos(t)"), ("fy", "y(t) =", "10*sin(t)"), ("t0", "t 시작", "0"),
           ("t1", "t 끝", "2*pi")],
    "정지": [],
}
SNAP = 0.5           # 그래프 클릭 좌표 단위 [mm]
COLORS = ["#1f77b4", "#2ca02c", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#7f7f7f"]


def g(x):
    """숫자를 짧게 (문자열에 넣을 때). cos 90° 같은 1e-17 찌꺼기는 0으로"""
    x = float(x)
    return "0" if abs(x) < 1e-12 else f"{x:.10g}"


def quiet(fn, *args, **kw):
    """traj.py가 print하는 안내문을 모아서 돌려준다 (화면 대신 정보 칸에 표시)"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        out = fn(*args, **kw)
    return out, buf.getvalue().strip()


def segments(tok, start):
    """토큰 하나 → traj 구간 객체 목록 (그림·끝점 계산용)"""
    moves, _ = quiet(traj.parse_path, tok, start=start)
    return [s for m in moves for s in m]


def make_token(item, p):
    """구간 하나 → (traj.py 경로 문자열 토큰, 끝점, 목록에 보일 이름, 안내)"""
    kind, v = item["kind"], item["vals"]
    n = {k: traj.num(x) for k, x in v.items()} if kind in ("직선", "원·원호", "타원", "사인파") else {}
    px, py = float(p[0]), float(p[1])
    note = ""
    if kind == "정지":
        return "S", np.array(p, float), "정지", ""
    if kind == "문자열":
        tok = v["tok"]
        segs = segments(tok, p)
        end = segs[-1].at(segs[-1].length)[0] if segs else np.array(p, float)
        return tok, end, f"문자열 {tok}", ""
    if kind == "직선":
        x, y = (px + n["x"], py + n["y"]) if item.get("rel") else (n["x"], n["y"])
        return f"L{g(x)},{g(y)}", np.array([x, y]), f"직선 → ({x:g}, {y:g})", ""
    if kind == "원·원호":
        cx, cy, deg = n["cx"], n["cy"], n["deg"]
        r = math.hypot(px - cx, py - cy)
        if r < 1e-9:
            raise ValueError("지금 위치가 중심과 같아서 반지름이 0이에요")
        th = math.atan2(py - cy, px - cx) + math.radians(deg)
        end = np.array([cx + r * math.cos(th), cy + r * math.sin(th)])
        return (f"A{g(cx)},{g(cy)},{g(deg)}", end,
                f"원호 중심 ({cx:g}, {cy:g}) {deg:g}°, r {r:.2f}", f"반지름 {r:.3f} mm (지금 위치 ~ 중심)")
    if kind == "타원":
        cx, cy, a, b, deg = n["cx"], n["cy"], n["a"], n["b"], n["deg"]
        if a <= 0 or b <= 0:
            raise ValueError("반지름 a, b는 0보다 커야 해요")
        t0 = math.atan2((py - cy) / b, (px - cx) / a) if (px, py) != (cx, cy) else 0.0
        t1 = t0 + math.radians(deg)
        q0 = (cx + a * math.cos(t0), cy + b * math.sin(t0))
        if math.hypot(q0[0] - px, q0[1] - py) > 1e-6:
            note = f"지금 위치가 타원 위가 아니라 ({q0[0]:.2f}, {q0[1]:.2f})까지 직선으로 먼저 가요"
        end = np.array([cx + a * math.cos(t1), cy + b * math.sin(t1)])
        tok = f"F{g(cx)}+{g(a)}*cos(t)|{g(cy)}+{g(b)}*sin(t)|{g(t0)}|{g(t1)}"
        return tok, end, f"타원 중심 ({cx:g}, {cy:g}) a {a:g} b {b:g} {deg:g}°", note
    if kind == "사인파":
        A, lam, L, ang = n["A"], n["lam"], n["len"], n["ang"]
        if lam <= 0 or L <= 0:
            raise ValueError("파장과 진행 거리는 0보다 커야 해요")
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        w = f"sin(2*pi*t/{g(lam)})"
        tok = (f"F{g(px)}+t*{g(c)}-{g(A)}*{w}*{g(s)}|{g(py)}+t*{g(s)}+{g(A)}*{w}*{g(c)}|0|{g(L)}")
        side = A * math.sin(2 * math.pi * L / lam)
        end = np.array([px + L * c - side * s, py + L * s + side * c])
        return tok, end, f"사인파 A {A:g} λ {lam:g} 길이 {L:g} 방향 {ang:g}°", ""
    if kind == "수식":
        fx, fy = v["fx"].replace(" ", ""), v["fy"].replace(" ", "")
        if "|" in fx + fy:
            raise ValueError("식 안에는 | 를 쓸 수 없어요")
        t0, t1 = traj.num(v["t0"]), traj.num(v["t1"])
        end = np.array([traj.expr(fx)(t1), traj.expr(fy)(t1)], float)
        q0 = np.array([traj.expr(fx)(t0), traj.expr(fy)(t0)], float)
        if np.hypot(*(q0 - p)) > 1e-6:
            note = f"곡선 시작점 ({q0[0]:.2f}, {q0[1]:.2f})까지 직선으로 먼저 가요"
        return f"F{fx}|{fy}|{v['t0'].replace(' ', '')}|{v['t1'].replace(' ', '')}", end, f"수식 x={fx}, y={fy}", note
    raise ValueError(kind)


def build_rows(items):
    """구간 목록 → [(토큰, 시작점, 끝점, 이름, 안내), ...] (앞 구간 끝점에서 다음 구간 시작)"""
    p, rows = np.zeros(2), []
    for it in items:
        tok, end, label, note = make_token(it, p)
        rows.append((tok, p.copy(), np.array(end, float), label, note))
        p = np.array(end, float)
    return rows


class App:
    def __init__(self, root):
        self.root = root
        root.title("경로 만들기 (path_gui.py, traj.py와 같은 궤적)")
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()      # 노트북 화면에 맞춰 창 크기
        root.geometry(f"{min(1400, sw - 60)}x{min(900, sh - 90)}+20+10")
        self.items = []                 # 확정된 구간
        self.edit = None                # 목록에서 골라 고치는 중인 번호 (None이면 새로 추가)
        self.job = None
        self.cand_start = np.zeros(2)
        self.vars = {k: {key: tk.StringVar(value=d) for key, _, d in f} for k, f in KINDS.items()}
        self.kind = tk.StringVar(value="직선")
        self.rel = tk.BooleanVar(value=False)
        self.autofit = tk.BooleanVar(value=True)
        vm, am = traj.auto_limits(traj.motor_info())
        self.vmax, self.amax = tk.StringVar(value=f"{vm:g}"), tk.StringVar(value=f"{am:g}")
        self.dmax = tk.StringVar(value="")          # 비우면 amax와 같음
        self.duration = tk.StringVar(value="")
        self.name = tk.StringVar(value="gui_path")
        for d in self.vars.values():
            for var in d.values():
                var.trace_add("write", lambda *a: self.schedule())
        for var in (self.rel, self.vmax, self.amax, self.dmax):
            var.trace_add("write", lambda *a: self.schedule())
        self.kind.trace_add("write", lambda *a: (self.build_form(), self.schedule()))
        self.build_ui()
        self.build_form()
        root.bind("<Return>", lambda e: self.commit())
        self.refresh()

    # ------------------------------------------------------------------ 화면 구성
    def build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        left = ttk.Frame(self.root)
        left.grid(row=0, column=0, sticky="nsew")
        outer = ttk.Frame(self.root)                    # 오른쪽 패널: 화면이 작으면 스크롤
        outer.grid(row=0, column=1, sticky="ns")
        cv = tk.Canvas(outer, highlightthickness=0)
        vs = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=vs.set)
        vs.pack(side=tk.RIGHT, fill=tk.Y)
        cv.pack(side=tk.LEFT, fill=tk.Y, expand=True)
        right = ttk.Frame(cv, padding=6)
        cv.create_window((0, 0), window=right, anchor="nw")
        right.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all"), width=right.winfo_reqwidth()))
        wheel = lambda e: cv.yview_scroll(int(-e.delta / 120), "units")
        cv.bind("<Enter>", lambda e: cv.bind_all("<MouseWheel>", wheel))
        cv.bind("<Leave>", lambda e: cv.unbind_all("<MouseWheel>"))

        self.fig = Figure(figsize=(8, 8))
        gs = self.fig.add_gridspec(2, 1, height_ratios=[4, 1.1], hspace=0.28)
        self.ax, self.ax2 = self.fig.add_subplot(gs[0]), self.fig.add_subplot(gs[1])
        self.canvas = FigureCanvasTkAgg(self.fig, master=left)
        self.toolbar = NavigationToolbar2Tk(self.canvas, left, pack_toolbar=False)
        self.toolbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self.canvas.mpl_connect("button_press_event", self.on_click)

        box = ttk.LabelFrame(right, text="구간 종류", padding=4)
        box.pack(fill=tk.X)
        for i, k in enumerate(KINDS):
            ttk.Radiobutton(box, text=k, value=k, variable=self.kind).grid(row=i // 3, column=i % 3, sticky="w", padx=4)

        self.form = ttk.LabelFrame(right, text="값 (식도 됨: 2*pi, 50/2)", padding=4)
        self.form.pack(fill=tk.X, pady=(6, 0))
        self.hint = ttk.Label(right, text="", foreground="#555", wraplength=330, justify="left")
        self.hint.pack(fill=tk.X)

        btn = ttk.Frame(right)
        btn.pack(fill=tk.X, pady=4)
        self.add_btn = ttk.Button(btn, text="추가 (Enter)", command=self.commit)
        self.add_btn.pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(btn, text="새로 추가 모드", command=self.new_mode).pack(side=tk.LEFT, expand=True, fill=tk.X)
        self.mode_lbl = ttk.Label(right, text="", foreground="#b05000")
        self.mode_lbl.pack(fill=tk.X)

        lst = ttk.LabelFrame(right, text="구간 목록 (클릭하면 고치기)", padding=4)
        lst.pack(fill=tk.BOTH, expand=True)
        self.listbox = tk.Listbox(lst, height=8, width=46, exportselection=False)
        self.listbox.pack(fill=tk.BOTH, expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select)
        lb = ttk.Frame(lst)
        lb.pack(fill=tk.X)
        for text, cmd in [("삭제", self.delete), ("위로", lambda: self.move(-1)), ("아래로", lambda: self.move(1)),
                          ("모두 지우기", self.clear)]:
            ttk.Button(lb, text=text, command=cmd).pack(side=tk.LEFT, expand=True, fill=tk.X)

        sp = ttk.LabelFrame(right, text="속도 (traj.py와 같은 사다리꼴)", padding=4)
        sp.pack(fill=tk.X, pady=(6, 0))
        for i, (t, var) in enumerate([("vmax [mm/s]", self.vmax), ("amax 가속도 [mm/s²]", self.amax),
                                      ("dmax 감속도 [mm/s²] (비우면 amax)", self.dmax),
                                      ("총 시간 [s] (저장할 때만, 비우면 vmax)", self.duration)]):
            ttk.Label(sp, text=t).grid(row=i, column=0, sticky="w")
            ttk.Entry(sp, textvariable=var, width=10).grid(row=i, column=1, sticky="e")
        ttk.Checkbutton(sp, text="그래프 자동 맞춤", variable=self.autofit,
                        command=self.schedule).grid(row=4, column=0, columnspan=2, sticky="w")

        self.info = ttk.Label(right, text="", wraplength=330, justify="left")
        self.info.pack(fill=tk.X, pady=(6, 0))

        st = ttk.LabelFrame(right, text="경로 문자열 (traj.py path \"...\")", padding=4)
        st.pack(fill=tk.X, pady=(6, 0))
        self.text = tk.Text(st, height=3, width=46, wrap="char")
        self.text.pack(fill=tk.X)
        sb = ttk.Frame(st)
        sb.pack(fill=tk.X)
        ttk.Button(sb, text="명령 복사", command=self.copy).pack(side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(sb, text="문자열 불러오기", command=self.load).pack(side=tk.LEFT, expand=True, fill=tk.X)

        sv = ttk.Frame(right)
        sv.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(sv, text="이름").pack(side=tk.LEFT)
        ttk.Entry(sv, textvariable=self.name, width=16).pack(side=tk.LEFT, padx=4)
        ttk.Button(sv, text="궤적 저장", command=self.save).pack(side=tk.LEFT, expand=True, fill=tk.X)

    def build_form(self):
        for w in self.form.winfo_children():
            w.destroy()
        k = self.kind.get()
        for i, (key, label, _) in enumerate(KINDS[k]):
            ttk.Label(self.form, text=label).grid(row=i, column=0, sticky="w")
            ttk.Entry(self.form, textvariable=self.vars[k][key], width=18).grid(row=i, column=1, sticky="ew", padx=4)
        if k == "직선":
            ttk.Checkbutton(self.form, text="상대좌표 (지금 위치에서 dx, dy)", variable=self.rel).grid(
                row=2, column=0, columnspan=2, sticky="w")
        if k == "정지":
            ttk.Label(self.form, text="값 없음. [추가]를 누르면 지금 위치에서 한 번 멈춰요").grid(row=0, column=0)
        self.form.columnconfigure(1, weight=1)

    # ------------------------------------------------------------------ 구간 편집
    def form_item(self):
        k = self.kind.get()
        return {"kind": k, "vals": {key: var.get() for key, var in self.vars[k].items()}, "rel": self.rel.get()}

    def commit(self):
        it = self.form_item()
        try:
            base = self.items[:self.edit] if self.edit is not None else self.items
            build_rows(base + [it])
        except Exception as e:
            messagebox.showerror("값 오류", str(e))
            return
        if self.edit is None:
            self.items.append(it)
        else:
            self.items[self.edit] = it
            self.edit = None
        self.refresh_list()
        self.schedule()

    def new_mode(self):
        self.edit = None
        self.listbox.selection_clear(0, tk.END)
        self.schedule()

    def on_select(self, _e):
        sel = self.listbox.curselection()
        if not sel:
            return
        i = sel[0]
        it = self.items[i]
        self.edit = i
        if it["kind"] in KINDS:
            self.kind.set(it["kind"])
            for key, val in it["vals"].items():
                self.vars[it["kind"]][key].set(val)
            self.rel.set(it.get("rel", False))
        self.schedule()

    def delete(self):
        sel = self.listbox.curselection()
        i = sel[0] if sel else len(self.items) - 1
        if 0 <= i < len(self.items):
            del self.items[i]
        self.edit = None
        self.refresh_list()
        self.schedule()

    def move(self, d):
        sel = self.listbox.curselection()
        if not sel:
            return
        i, j = sel[0], sel[0] + d
        if 0 <= j < len(self.items):
            self.items[i], self.items[j] = self.items[j], self.items[i]
            self.edit = None
            self.refresh_list()
            self.listbox.selection_set(j)
            self.schedule()

    def clear(self):
        if self.items and messagebox.askyesno("모두 지우기", "구간을 모두 지울까요?"):
            self.items, self.edit = [], None
            self.refresh_list()
            self.schedule()

    def refresh_list(self):
        self.listbox.delete(0, tk.END)
        try:
            rows = build_rows(self.items)
        except Exception:
            rows = [(None, None, None, it["kind"], "") for it in self.items]
        for i, r in enumerate(rows):
            self.listbox.insert(tk.END, f"{i + 1}. {r[3]}")

    def load(self):
        s = simpledialog.askstring("문자열 불러오기", "traj.py 경로 문자열 (지금 목록 뒤에 붙어요):", parent=self.root)
        if not s:
            return
        toks = re.findall(r"[Ff][^|]*\|[^|]*\|[^|]*\|\s*\S+|\S+", s.replace(";", " "))
        new = [{"kind": "정지", "vals": {}} if t.upper() == "S" else {"kind": "문자열", "vals": {"tok": t}}
               for t in toks]
        try:
            build_rows(self.items + new)
        except Exception as e:
            messagebox.showerror("문자열 오류", str(e))
            return
        self.items += new
        self.refresh_list()
        self.schedule()

    def on_click(self, ev):
        mode = getattr(self.toolbar, "mode", "")
        if ev.inaxes is not self.ax or getattr(mode, "name", mode) not in ("NONE", "") or ev.xdata is None:
            return
        x, y = round(ev.xdata / SNAP) * SNAP, round(ev.ydata / SNAP) * SNAP
        k, v = self.kind.get(), self.vars[self.kind.get()]
        if k == "직선":
            if self.rel.get():
                x, y = x - self.cand_start[0], y - self.cand_start[1]
            v["x"].set(f"{x:g}")
            v["y"].set(f"{y:g}")
        elif k in ("원·원호", "타원"):
            v["cx"].set(f"{x:g}")
            v["cy"].set(f"{y:g}")
        elif k == "사인파":
            dx, dy = x - self.cand_start[0], y - self.cand_start[1]
            v["ang"].set(f"{math.degrees(math.atan2(dy, dx)):.4g}")
            v["len"].set(f"{math.hypot(dx, dy):.4g}")

    # ------------------------------------------------------------------ 계산과 그림
    def schedule(self):
        if self.job:
            self.root.after_cancel(self.job)
        self.job = self.root.after(250, self.refresh)

    def get_dmax(self):
        """감속도 칸: 비우면 None (= amax와 같음)"""
        s = self.dmax.get().strip()
        if not s:
            return None
        d = traj.num(s)
        if d <= 0:
            raise ValueError
        return d

    def committed_text(self):
        return " ".join(r[0] for r in build_rows(self.items))

    def refresh(self):
        self.job = None
        try:
            vmax, amax = traj.num(self.vmax.get()), traj.num(self.amax.get())
            self.get_dmax()
            if vmax <= 0 or amax <= 0:
                raise ValueError
        except Exception:
            self.info.config(text="vmax, amax, dmax는 0보다 큰 숫자로 넣어 주세요 (dmax는 비워도 됨)",
                             foreground="#c00000")
            return
        try:
            rows = build_rows(self.items)
        except Exception as e:
            self.info.config(text=f"목록 오류: {e}", foreground="#c00000")
            return
        # 미리보기: 새로 추가면 맨 뒤, 고치는 중이면 그 자리
        idx = len(self.items) if self.edit is None else self.edit
        prev_items = list(self.items)
        cand_err = ""
        try:
            if self.edit is None:
                prev_items.append(self.form_item())
            else:
                prev_items[self.edit] = self.form_item()
            prows = build_rows(prev_items)
        except Exception as e:
            cand_err, prows, idx = f"미리보기 안 됨: {e}", rows, None
        self.cand_start = prows[idx][1] if idx is not None and idx < len(prows) else (rows[-1][2] if rows else np.zeros(2))
        self.mode_lbl.config(text="" if self.edit is None else
                             f"{self.edit + 1}번 구간 고치는 중 → [추가]를 누르면 바뀌어요")
        self.add_btn.config(text="추가 (Enter)" if self.edit is None else f"{self.edit + 1}번 바꾸기 (Enter)")
        hint = prows[idx][4] if idx is not None and idx < len(prows) else ""
        self.hint.config(text=cand_err or hint, foreground="#c00000" if cand_err else "#555")

        text = " ".join(r[0] for r in prows)
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", self.committed_text())
        self.draw(prows, idx, text, vmax, amax)

    def draw(self, rows, idx, text, vmax, amax):
        ax, ax2 = self.ax, self.ax2
        lim = (ax.get_xlim(), ax.get_ylim())
        ax.clear()
        ax2.clear()
        span = 1.0
        pts = [np.zeros((1, 2))]
        segs_by_row = []
        for tok, start, end, label, note in rows:
            segs = segments(tok, start) if tok != "S" else []
            segs_by_row.append(segs)
            pts += [s.dense() for s in segs]
        allp = np.vstack(pts)
        span = max(float(np.ptp(allp[:, 0])), float(np.ptp(allp[:, 1])), 1.0)
        for i, ((tok, start, end, label, note), segs) in enumerate(zip(rows, segs_by_row)):
            cand = i == idx
            color = "#ff7f0e" if cand else COLORS[i % len(COLORS)]
            for s in segs:
                d = s.dense()
                ax.plot(d[:, 0], d[:, 1], "--" if cand else "-", color=color, lw=2.4 if cand else 1.8)
                pos, tan, _ = s.at(s.length / 2)
                h = 0.025 * span
                ax.annotate("", xy=pos + tan * h, xytext=pos - tan * h,
                            arrowprops=dict(arrowstyle="-|>", color=color, lw=1.2, mutation_scale=14))
            if segs:
                pos = segs[len(segs) // 2].at(segs[len(segs) // 2].length / 2)[0]
                ax.annotate("새" if cand and self.edit is None else str(i + 1), pos, textcoords="offset points",
                            xytext=(6, 6), color=color, fontsize=10, weight="bold")
        ax.plot(0, 0, "o", color="green", ms=8, label="출발 (0, 0)")

        info = []
        data = None
        if text.strip():
            try:
                moves, msg = quiet(traj.parse_path, text)
                if moves:
                    data, _ = quiet(traj.make, moves, vmax, amax, dmax=self.get_dmax())
                    stops = [m[-1].at(m[-1].length)[0] for m in moves[:-1]]
                    if stops:
                        st = np.array(stops)
                        ax.plot(st[:, 0], st[:, 1], "x", color="red", ms=9, mew=2, label="정지")
                    end = moves[-1][-1].at(moves[-1][-1].length)[0]
                    ax.plot(*end, "s", color="red", ms=7, label="끝")
                    L = sum(s.length for m in moves for s in m)
                    info.append(f"길이 {L:.2f} mm, 정지 {len(moves) - 1}번, 끝점 ({end[0]:.2f}, {end[1]:.2f})")
                    r = min([s.r for m in moves for s in m if isinstance(s, traj.Arc)] +
                            [s.min_radius() for m in moves for s in m if isinstance(s, traj.Curve)] + [math.inf])
                    if r < math.inf:
                        info.append(f"가장 급한 곡선 반지름 {r:.2f} mm → vmax에서 구심가속도 {vmax ** 2 / r:.2f} mm/s²")
            except Exception as e:
                info.append(f"궤적 계산 오류: {e}")
        ax.set_aspect("equal", adjustable="datalim")
        ax.grid(alpha=0.3)
        ax.set_xlabel("X [mm]")
        ax.set_ylabel("Y [mm]")
        ax.legend(loc="upper right", fontsize=8)
        if not self.autofit.get() and lim[0] != (0.0, 1.0):
            ax.set_xlim(*lim[0])
            ax.set_ylim(*lim[1])

        warn = False
        if data is not None:
            tr = data[0]
            t, vx, vy = tr[:, 0], tr[:, 3], tr[:, 4]
            ax2.plot(t, np.hypot(vx, vy), color="k", lw=1.4, label="경로 속도")
            ax2.plot(t, np.abs(vx), color="#1f77b4", lw=0.9, label="|vx|")
            ax2.plot(t, np.abs(vy), color="#d62728", lw=0.9, label="|vy|")
            minfo = traj.motor_info()
            mv, tau = minfo if minfo else (6.45, 0.0)
            ax2.axhline(0.8 * mv, color="r", ls=":", lw=1, label=f"모터 최고속도 80% ({'motor.txt' if minfo else '기본 6.45'})")
            pk = max(np.abs(vx).max(), np.abs(vy).max())
            info.insert(0, f"시간 {t[-1]:.2f} s, 축 최고속도 X {np.abs(vx).max():.2f} / Y {np.abs(vy).max():.2f} mm/s")
            if pk > 0.8 * mv:
                info.append(f"경고: 축 속도가 모터 최고속도({mv:.2f})의 80 %를 넘어요 → vmax 낮추기")
                warn = True
            if tau > 0:
                need = (pk + tau * np.abs(tr[:, 5:7]).max()) / mv * 100
                if need > 95:
                    info.append(f"경고: PWM 약 {need:.0f} % 필요 → vmax 또는 amax 낮추기")
                    warn = True
            ax2.legend(loc="upper right", fontsize=7, ncol=4)
        ax2.set_xlabel("시간 [s]")
        ax2.set_ylabel("속도 [mm/s]")
        ax2.grid(alpha=0.3)
        self.info.config(text="\n".join(info), foreground="#c00000" if warn else "#000")
        self.canvas.draw_idle()

    # ------------------------------------------------------------------ 결과
    def copy(self):
        cmd = f'python3 traj.py path "{self.committed_text()}" --vmax {self.vmax.get()} --amax {self.amax.get()}'
        if self.dmax.get().strip():
            cmd += f" --dmax {self.dmax.get().strip()}"
        if self.duration.get().strip():
            cmd += f" --duration {self.duration.get().strip()}"
        self.root.clipboard_clear()
        self.root.clipboard_append(cmd)
        self.info.config(text="복사됨:\n" + cmd, foreground="#006000")

    def save(self):
        if not self.items:
            messagebox.showinfo("저장", "구간을 먼저 추가해 주세요")
            return
        name = re.sub(r"[^0-9A-Za-z_.-]+", "_", self.name.get().strip()) or "gui_path"
        try:
            vmax, amax = traj.num(self.vmax.get()), traj.num(self.amax.get())
            moves, _ = quiet(traj.parse_path, self.committed_text())
            self.root.config(cursor="watch")
            self.root.update()
            if self.duration.get().strip():
                (data, v), _ = quiet(traj.make_for_duration, moves, traj.num(self.duration.get()), amax,
                                     self.get_dmax())
                extra = f"\n총 시간에 맞춘 vmax {v:.3f} mm/s"
            else:
                data, _ = quiet(traj.make, moves, vmax, amax, dmax=self.get_dmax())
                extra = ""
            (f, _, _), _ = quiet(traj.save, name, data)
        except Exception as e:
            messagebox.showerror("저장 실패", str(e))
            return
        finally:
            self.root.config(cursor="")
        extra += "\n(점선 미리보기는 저장에 안 들어가요. [추가]한 구간만 저장)"
        messagebox.showinfo("저장", f"{f}\n{len(data[0])}줄, {data[0][-1, 0]:.2f} s{extra}\n\n"
                                  f"실행: sudo ./XY_CONTROL pos traj/{name}.csv")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
