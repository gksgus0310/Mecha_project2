"""Edit PATH, VMAX and AMAX, then run python3 path.py."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from traj_3axis import build, group, path_commands, save

VMAX = 3.0  # mm/s
AMAX = 15.0  # mm/s²
PATH = [("L", 50, 50, 30), ("L", 0, 25, 50)]
# PATH = [("A", 10, 0, 0, 360, "XZ")]
# PATH = [("F", "10-10*cos(t)", "10*sin(t)", "5*t/(2*pi)", 0, 2*math.pi)]

if __name__ == "__main__":
    try:
        rows = save(Path("traj.csv"), build(group(path_commands(PATH)), VMAX, AMAX),
                    Path("path.csv"))
    except (ValueError, ArithmeticError, SyntaxError, TypeError) as exc:
        raise SystemExit(str(exc)) from exc
    print(f"traj.csv, path.csv: {len(rows)} samples, {rows[-1, 0]:.2f} s")
