"""Fit XYZ open-loop logs with the original late-window position regression."""
import re
import sys
from pathlib import Path

import numpy as np

HEADER = "t,xr,yr,zr,x,y,z,vxr,vyr,vzr,vx,vy,vz,ux,uy,uz"
MOTOR_FILE = Path(__file__).resolve().parent / "motor_3axis.txt"


def identify(source, output=MOTOR_FILE):
    with Path(source).open(encoding="utf-8") as file:
        metadata = file.readline()
        if not re.search(r"\bmode ident\b", metadata) or file.readline().strip() != HEADER:
            raise ValueError("expected an XYZ ident CSV")
        log = np.genfromtxt(file, delimiter=",", names=HEADER, ndmin=1)
    if log.size < 4 or log["t"][-1] <= 0:
        raise ValueError("need at least four samples for identification")
    t = log["t"]
    late = t >= t[-1] * 0.5
    motors = []
    for axis in "xyz":
        duty = log["u" + axis][1]
        v, c = np.polyfit(t[late], log[axis][late], 1)
        if not np.isfinite([duty, v, c]).all() or duty == 0 or abs(v) < 1e-6:
            raise ValueError(f"{axis.upper()}: no usable steady-state response")
        axis = axis.upper()
        tau = -c / v
        kv = abs(duty / v)
        vmax = 100 / kv
        sign = "OK" if np.sign(v) == np.sign(duty) else "reversed: review encoder sign"
        print(f"{axis}: duty {duty:g}%, steady speed {v:.3f} mm/s, "
              f"max speed {vmax:.3f} mm/s, tau {tau:.3f} s, encoder {sign}")
        print(f"    FF_{axis} {kv:.6f} {kv * max(0.0, tau):.6f}")
        motors.append(f"{axis} {vmax:.3f} {max(0.0, tau):.4f}")
    Path(output).write_text("\n".join(motors) + "\n", encoding="utf-8")
    print(f"Saved {output}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 ident_3axis.py <xyz-ident.csv>")
    try:
        identify(sys.argv[1])
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
