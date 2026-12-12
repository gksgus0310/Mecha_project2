"""XYZ geometry and ADBI sampling using the original 10 ms trapezoid."""
import ast
import math
import re
from pathlib import Path

import numpy as np

from traj import DT, Line, auto_limits, trapezoid

ORIGIN = (0.0, 0.0, 0.0)
OUT = Path(__file__).resolve().parent / "traj_3axis"
HEADER = "t,xr,yr,zr,vxr,vyr,vzr,axr,ayr,azr"
PLANES = {"XY": (0, 0, 1), "XZ": (0, -1, 0), "YZ": (1, 0, 0)}
FUNCTIONS = {name: getattr(np, name) for name in
             ("sin", "cos", "tan", "arcsin", "arccos", "arctan", "sqrt",
              "exp", "log", "log10", "sinh", "cosh", "tanh", "abs")}
FUNCTIONS.update(asin=np.arcsin, acos=np.arccos, atan=np.arctan,
                 atan2=np.arctan2, hypot=np.hypot)


def vector(values):
    xyz = np.asarray(values, dtype=float)
    if xyz.shape != (3,) or not np.isfinite(xyz).all():
        raise ValueError("expected three finite coordinates")
    return xyz


def point(text):
    return vector(text.split(","))


def unit_normal(plane):
    values = PLANES.get(plane.upper()) if isinstance(plane, str) else plane
    if values is None:
        values = point(plane)
    n = vector(values)
    length = np.linalg.norm(n)
    if not np.isfinite(length) or length == 0:
        raise ValueError("plane normal must be nonzero")
    return n / length


class Arc3:
    """Circular arc in the supplied plane, with optional rise along its normal."""

    def __init__(self, start, center, degrees, plane="XY", rise=0.0):
        self.center = vector(center)
        self.normal = unit_normal(plane)
        radial = vector(start) - self.center
        self.radius = float(np.linalg.norm(radial))
        if not self.radius or abs(radial @ self.normal) > 1e-8 * self.radius:
            raise ValueError("arc start must be in the plane through the center, away from the center")
        if not math.isfinite(degrees) or not degrees or not math.isfinite(rise):
            raise ValueError("arc sweep must be finite and nonzero, and rise must be finite")
        self.radial = radial / self.radius
        self.side = np.cross(self.normal, self.radial)
        self.direction = math.copysign(1.0, degrees)
        self.flat_length = self.radius * abs(math.radians(degrees))
        self.length = math.hypot(self.flat_length, rise)
        self.flat_ratio = self.flat_length / self.length
        self.rise_ratio = rise / self.length

    def at(self, s):
        theta = self.direction * s * self.flat_ratio / self.radius
        c, sn = math.cos(theta), math.sin(theta)
        radial = c * self.radial + sn * self.side
        tangent = self.direction * self.flat_ratio * (-sn * self.radial + c * self.side)
        p = self.center + self.radius * radial + s * self.rise_ratio * self.normal
        tangent += self.rise_ratio * self.normal
        return p, tangent, -radial * self.flat_ratio**2 / self.radius

    def dense(self):
        s = np.linspace(0, self.length, max(8, math.ceil(self.length / 0.05) + 1))
        return np.array([self.at(value)[0] for value in s])


def formula(expression, t):
    """Evaluate scalar math expressions on a parameter grid."""
    tree = ast.parse(expression, mode="eval")
    names = {"t": t, "pi": math.pi, "e": math.e, **FUNCTIONS}
    allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name,
               ast.Load, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div,
               ast.Pow, ast.UAdd, ast.USub)
    nodes = list(ast.walk(tree))
    if len(nodes) > 128:
        raise ValueError("curve expression is too long")
    for node in nodes:
        if not isinstance(node, allowed):
            raise ValueError("unsupported curve expression")
        if isinstance(node, ast.Name) and node.id not in names:
            raise ValueError(f"unsupported curve name {node.id}")
        if isinstance(node, ast.Call) and (
            not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS
        ):
            raise ValueError("curve calls must use a supported math function")
        if isinstance(node, ast.Constant):
            if type(node.value) not in (int, float) or not math.isfinite(node.value):
                raise ValueError("curve constants must be finite numbers")
            node.value = float(node.value)
    with np.errstate(all="ignore"):
        value = eval(compile(tree, "<curve>", "eval"), {"__builtins__": {}}, names)
    return np.broadcast_to(np.asarray(value, float), t.shape)


class Curve:
    """Sample a regular parametric curve and invert accumulated arc length."""

    def __init__(self, x, y, z, first, last):
        if not math.isfinite(first) or not math.isfinite(last) or first == last:
            raise ValueError("curve parameter range must be finite and nonzero")
        t = np.linspace(first, last, 4097)
        self.points = np.column_stack([formula(expr, t) for expr in (x, y, z)])
        dp = np.gradient(self.points, axis=0, edge_order=2)
        speed = np.linalg.norm(dp, axis=1)
        ds = np.linalg.norm(np.diff(self.points, axis=0), axis=1)
        if not np.isfinite(self.points).all() or not np.isfinite(speed).all() or (
            np.any(speed <= 1e-12) or np.any(ds <= 1e-12)
        ):
            raise ValueError("curve must be finite and have a nonzero tangent throughout")
        self.distances = np.r_[0, np.cumsum(ds)]
        self.length = float(self.distances[-1])
        self.tangents = dp / speed[:, None]
        self.curvatures = np.gradient(self.tangents, axis=0, edge_order=2) / speed[:, None]

    def at(self, s):
        def interpolate(values):
            return np.array([np.interp(s, self.distances, column) for column in values.T])

        tangent = interpolate(self.tangents)
        tangent /= np.linalg.norm(tangent)
        curvature = interpolate(self.curvatures)
        curvature -= (curvature @ tangent) * tangent
        return interpolate(self.points), tangent, curvature

    def dense(self):
        return self.points


def group(segments):
    """Keep tangent-continuous segments together and stop at other joints."""
    moves = []
    previous = None
    for segment in segments:
        if segment is None or isinstance(segment, float):
            if isinstance(segment, float):
                moves.append(segment)
            previous = None
            continue
        if segment.length < 1e-9:
            continue
        start, tangent, _ = segment.at(0)
        if previous is None:
            moves.append([segment])
        else:
            end, old_tangent, _ = previous.at(previous.length)
            if np.linalg.norm(start - end) > 1e-6:
                raise ValueError("adjacent segments must share an endpoint")
            if old_tangent @ tangent < math.cos(math.radians(1)):
                moves.append([segment])
            else:
                moves[-1].append(segment)
        previous = segment
    return moves


def length_and_waits(moves):
    return [(0.0, round(move / DT)) if isinstance(move, float)
            else (sum(s.length for s in move), 0) for move in moves]


def samples(plan, vmax, amax):
    count = 0
    for length, wait in plan:
        peak = min(vmax, math.sqrt(length * amax))
        if peak:
            ta = peak / amax
            count += math.ceil((2 * ta + (length - peak * ta) / peak) / DT)
        count += wait
    return count


def build(moves, vmax, amax, duration=None):
    if not moves:
        raise ValueError("path needs at least one segment or wait")
    if not all(math.isfinite(v) and v > 0 for v in (vmax, amax)):
        raise ValueError("vmax and amax must be positive")
    first = next((m[0] for m in moves if isinstance(m, list)), None)
    if first is not None:
        start = first.at(0)[0]
        if np.linalg.norm(start) > 1e-9:
            lead = [[Line(ORIGIN, start)]]
            index = next(i for i, m in enumerate(moves) if isinstance(m, list))
            moves = moves[:index] + lead + moves[index:]
    plan = length_and_waits(moves)
    if duration is not None:
        if not math.isfinite(duration) or not DT <= duration <= 119.97:
            raise ValueError("duration must be within 0.01 to 119.97 s")
        if samples(plan, vmax, amax) * DT > duration + 1e-9:
            raise ValueError("duration is shorter than allowed by vmax and amax")
        low, high = 0.0, vmax
        for _ in range(50):
            mid = (low + high) / 2
            if samples(plan, mid, amax) * DT > duration + 1e-9:
                low = mid
            else:
                high = mid
        if high > 0 and any(length for length, _ in plan):
            vmax = high
    if samples(plan, vmax, amax) > 11998:
        raise ValueError("trajectory exceeds the controller sample capacity")
    rows, path = [], []
    current = np.zeros(3)
    for move in moves:
        if isinstance(move, float):
            if not rows:
                rows.append([*current, 0, 0, 0, 0, 0, 0])
            rows.extend([[*current, 0, 0, 0, 0, 0, 0]] * round(move / DT))
            continue
        bounds = np.cumsum([0.0] + [s.length for s in move])
        s, v, a = trapezoid(bounds[-1], vmax, amax)
        for k in range(1 if rows else 0, len(s)):
            i = min(np.searchsorted(bounds, s[k], side="right") - 1, len(move) - 1)
            current, tangent, curvature = move[i].at(s[k] - bounds[i])
            speed = v[k] * tangent
            acceleration = a[k] * tangent + v[k]**2 * curvature
            rows.append([*current, *speed, *acceleration])
        path.extend(g.dense() for g in move)
    return np.column_stack([np.arange(len(rows)) * DT, rows]), (
        np.vstack(path) if path else np.array([ORIGIN])
    )


def path_commands(commands):
    current = np.zeros(3)
    for command in commands:
        kind, *args = command
        if kind == "L":
            segment = Line(current, vector(args))
        elif kind == "A":
            x, y, z, degrees, *plane = args
            segment = Arc3(current, (x, y, z), degrees, plane[0] if plane else "XY")
        elif kind == "F":
            segment = Curve(*args)
            first = segment.at(0)[0]
            if np.linalg.norm(current - first) > 1e-6:
                yield Line(current, first)
        elif kind == "S" and not args:
            yield None
            continue
        elif kind == "W" and len(args) == 1 and math.isfinite(args[0]) and args[0] > 0:
            yield float(args[0])
            continue
        else:
            raise ValueError(f"invalid path command {command}")
        yield segment
        current = segment.at(segment.length)[0]


def parse_path(text):
    for token in text.replace(";", " ").split():
        kind, fields = token[0].upper(), token[1:].split(",")
        if kind == "L" and len(fields) == 3:
            yield ("L", *map(float, fields))
        elif kind == "S" and token[1:] == "":
            yield ("S",)
        elif kind == "W" and len(fields) == 1:
            yield ("W", float(fields[0]))
        elif kind in ("A", "C") and len(fields) >= 3:
            coords = tuple(map(float, fields[:3]))
            angle = float(fields[3]) if len(fields) > 3 else 1.0
            if kind == "C":
                angle *= 360.0
            elif len(fields) < 4:
                raise ValueError("A requires a sweep in degrees")
            yield ("A", *coords, angle, ",".join(fields[4:]) or "XY")
        else:
            raise ValueError(f"invalid XYZ path token {token}")


def motor_info():
    path = Path(__file__).resolve().parent / "motor_3axis.txt"
    if not path.is_file():
        return None
    motors = {}
    for line in path.read_text().splitlines():
        axis, maximum, tau = line.split()
        values = float(maximum), float(tau)
        if axis in motors or not all(math.isfinite(v) for v in values) or values[0] <= 0 or values[1] < 0:
            raise ValueError(f"invalid identification data in {path.name}")
        motors[axis] = values
    if set(motors) != set("XYZ"):
        raise ValueError(f"{path.name} must contain X, Y and Z")
    return min(v[0] for v in motors.values()), max(v[1] for v in motors.values())


def save(filename, data, path_file=None):
    rows, path = data
    filename.parent.mkdir(parents=True, exist_ok=True)
    np.savetxt(filename, rows, delimiter=",", fmt="%.5f", header=HEADER, comments="")
    if path is not None:
        path_file = path_file or filename.with_name(filename.stem + "_path.csv")
        np.savetxt(path_file, path, delimiter=",", fmt="%.5f", header="x,y,z", comments="")
    return rows


def run_cli(o):
    info = motor_info()
    v_auto, a_auto = auto_limits(info)
    vmax = v_auto if o.vmax is None else o.vmax
    amax = a_auto if o.amax is None else o.amax
    kind = o.kind
    name = kind
    if kind in ("step", "velstep"):
        values = vector(o.args)
        duration = o.time if o.time is not None else (
            max(abs(values)) / 5.0 + 3.0 if kind == "step" else 4.0
        )
        if not math.isfinite(duration) or not DT <= duration <= 119.97:
            raise ValueError("step time must be within 0.01 to 119.97 s")
        t = np.arange(round(duration / DT) + 1) * DT
        zeros = np.zeros((len(t), 3))
        target = np.broadcast_to(values, zeros.shape)
        if kind == "step":
            data = (np.column_stack([t, target, zeros, zeros]), Line(ORIGIN, values).dense())
        else:
            data = (np.column_stack([t, t[:, None] * target, target, zeros]), None)
        name += "_" + "_".join(f"{v:g}" for v in values)
    else:
        if kind == "trap":
            if len(o.args) != 1:
                raise ValueError("trap expects a single travel distance")
            end = np.zeros(3)
            end["xyz".index(o.axis or "x")] = float(o.args[0])
            segments = [Line(ORIGIN, vector(end))]
            name += "_" + (o.axis or "x") + o.args[0]
        elif kind in ("line", "poly"):
            path = [point(arg) for arg in o.args]
            if len(path) == 1:
                path.insert(0, ORIGIN)
            if len(path) < 2 or (kind == "line" and len(path) != 2):
                raise ValueError(f"{kind} requires XYZ endpoints")
            segments = [Line(a, b) for a, b in zip(path, path[1:])]
            name += "_" + "_".join("-".join(f"{v:g}" for v in p) for p in path)
        elif kind == "path":
            path = " ".join(o.args)
            segments = list(path_commands(parse_path(path)))
            name += "_" + path
        elif kind == "curve":
            if len(o.args) != 3:
                raise ValueError("curve expects three quoted expressions in t")
            segments = [Curve(*o.args, *o.parameter_range)]
        else:
            if o.args:
                raise ValueError(f"{kind} takes coordinates through --start and --center")
            start = ORIGIN if o.start == "0,0" else point(o.start)
            center = (10, 0, 0) if o.center == "10,0" else point(o.center)
            degrees = o.sweep if kind == "arc" else 360.0 * o.turns
            if degrees is None:
                raise ValueError("arc requires --sweep DEGREES")
            if o.cw:
                degrees = -abs(degrees)
            plane = o.plane or "XY"
            if kind == "helix" and plane.upper() != "XY":
                raise ValueError("helix uses XY with rise along Z")
            segments = [Arc3(start, center, degrees, plane, o.rise if kind == "helix" else 0.0)]
        moves = group(segments)
        if not moves and segments and isinstance(segments[0], Line):
            moves = [[segments[0]]]
        data = build(moves, vmax, amax, o.duration)
    name = o.name or re.sub(r"[^0-9A-Za-z.-]+", "_", name).strip("_")[:72]
    if not re.fullmatch(r"[0-9A-Za-z_][0-9A-Za-z_.-]{0,71}", name):
        raise ValueError("name must be a filename stem of 1 to 72 characters")
    filename = OUT / f"{name}.csv"
    rows = save(filename, data)
    peak = np.abs(rows[:, 4:7]).max(axis=0)
    print(f"{filename} ({len(rows)} rows, {rows[-1, 0]:.2f} s)")
    print(f"  end {rows[-1, 1:4]} mm; peak XYZ speed {peak} mm/s")
    motor_max, tau = (o.motor_vmax, 0.0) if o.motor_vmax else info or (4.5, 0.15)
    if peak.max() > 0.8 * motor_max:
        print(f"  WARNING: axis speed exceeds 80% of motor max {motor_max:g} mm/s")
    peak_acceleration = np.abs(rows[:, 7:10]).max()
    if tau and peak.max() + tau * peak_acceleration > 0.95 * motor_max:
        print("  WARNING: estimated feed-forward exceeds 95% PWM")
