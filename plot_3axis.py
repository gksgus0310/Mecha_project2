"""Plot XYZ logs, including closest-point contour error on the target polyline."""
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from plot_xy import contour_error_nd

HERE = Path(__file__).resolve().parent
LOG = ("t", "xr", "yr", "zr", "x", "y", "z", "vxr", "vyr", "vzr",
       "vx", "vy", "vz", "ux", "uy", "uz")


def csv_header(path):
    with Path(path).open(encoding="utf-8") as file:
        line = file.readline()
        if line.startswith("#"):
            line = file.readline()
    return tuple(line.strip().split(","))


def columns(log, names):
    return np.column_stack([log[name] for name in names])


def metrics(log, path):
    actual = columns(log, "xyz")
    reference = columns(log, ("xr", "yr", "zr"))
    tracking = reference - actual
    contour = contour_error_nd(actual, path)
    return tracking, contour


def load_path(path):
    if csv_header(path) != tuple("xyz"):
        raise ValueError(f"{path} must have the header x,y,z")
    values = np.loadtxt(path, delimiter=",", skiprows=1, ndmin=2)
    if values.shape[1] != 3 or not len(values) or not np.isfinite(values).all():
        raise ValueError(f"{path} has invalid XYZ path data")
    return values


def render(log, mode, csv, explicit_path=None, output=None, title=None):
    if log.dtype.names != LOG or not log.size:
        raise ValueError("expected a nonempty XYZ control log")
    log = np.atleast_1d(log)
    if not np.isfinite(columns(log, LOG)).all():
        raise ValueError("XYZ log contains nonfinite samples")
    stem = Path(csv).stem
    name = re.sub(r"^\d{8}_\d{6}(?:_\d{2})?_xyz_(pos|vel|ident)_", "", stem)
    out = Path(output) if output else HERE / "figs_3axis" / stem
    out.parent.mkdir(parents=True, exist_ok=True)
    title = title or stem
    actual = columns(log, "xyz")
    reference = columns(log, ("xr", "yr", "zr"))
    if explicit_path:
        path = load_path(explicit_path)
    elif mode == "pos":
        pfile = HERE / "traj_3axis" / f"{name}_path.csv"
        path = load_path(pfile) if pfile.is_file() else reference
    else:
        path = None

    time = log["t"]
    fig, panels = plt.subplots(4 if mode != "ident" else 3, 1, sharex=True, figsize=(9, 9))
    for i, k in enumerate("xyz"):
        for ax, values, target in ((panels[0], k, k + "r"),
                                   (panels[1], "v" + k, "v" + k + "r")):
            if mode != "ident":
                ax.plot(time, log[target], "--", color=f"C{i}", lw=1)
            ax.plot(time, log[values], color=f"C{i}", label=k.upper())
        panels[2].plot(time, log["u" + k], color=f"C{i}", label=k.upper())
        if mode != "ident":
            if mode == "vel":
                error = log["v" + k + "r"] - log["v" + k]
            else:
                error = reference[:, i] - actual[:, i]
            panels[3].plot(time, error, color=f"C{i}", label=k.upper())
    labels = ["Position [mm]", "Velocity [mm/s]", "PWM [%]"]
    labels.append("Velocity error [mm/s]" if mode == "vel" else "Tracking error [mm]")
    for ax, label in zip(panels, labels):
        ax.set_ylabel(label)
        ax.grid(alpha=0.25)
        ax.legend(ncol=3)
    panels[-1].set_xlabel("Time [s]")
    panels[0].set_title(title)
    fig.tight_layout()
    fig.savefig(f"{out}_time.png", dpi=150)
    plt.close(fig)

    if mode != "ident":
        error = reference - actual
        tracking = np.linalg.norm(error, axis=1)
        print(f"Max position tracking XYZ [mm]: {np.max(np.abs(error), axis=0)}")
        print(f"Max position tracking [mm]: {tracking.max():.6f}")
        print(f"Final position error XYZ [mm]: {error[-1]}")
        print(f"Final position error [mm]: {tracking[-1]:.6f}")
    pwm = np.abs(columns(log, ("ux", "uy", "uz"))).max(axis=0)
    print(f"Peak PWM XYZ [%]: {pwm}; saturated axes: {np.array(list('XYZ'))[pwm >= 100]}")
    if path is not None and mode == "pos":
        _, contour = metrics(log, path)
        rms, maximum = np.sqrt(np.mean(contour**2)), np.max(contour)
        print(f"Contour max {maximum:.6f} mm, RMS {rms:.6f} mm")
        fig = plt.figure(figsize=(10, 9), layout="constrained")
        ax3 = fig.add_subplot(221, projection="3d")
        ax3.plot(*path.T, "k--", label="Target")
        ax3.plot(*actual.T, color="C0", label="Actual")
        combined = np.vstack([path, actual])
        middle = (combined.min(axis=0) + combined.max(axis=0)) / 2
        radius = max(np.ptp(combined, axis=0).max() * 0.55, 0.001)
        for center, limits in zip(middle, (ax3.set_xlim, ax3.set_ylim, ax3.set_zlim)):
            limits(center - radius, center + radius)
        ax3.set_box_aspect((1, 1, 1))
        ax3.set_xlabel("X [mm]"); ax3.set_ylabel("Y [mm]"); ax3.set_zlabel("Z [mm]")
        ax3.legend()
        for index, (i, j) in enumerate(((0, 1), (0, 2), (1, 2)), 2):
            panel = fig.add_subplot(2, 2, index)
            panel.plot(path[:, i], path[:, j], "k--")
            panel.plot(actual[:, i], actual[:, j], color="C0")
            panel.set_xlabel(f"{'XYZ'[i]} [mm]")
            panel.set_ylabel(f"{'XYZ'[j]} [mm]")
            panel.set_aspect("equal", adjustable="datalim")
            panel.grid(alpha=0.25)
        fig.suptitle(title)
        fig.savefig(f"{out}_xyz.png", dpi=150)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(9, 4))
        ax.plot(time, contour * 1000, color="C1")
        ax.set(xlabel="Time [s]", ylabel="Contour error [µm]",
               title=f"Max {maximum * 1000:.1f} µm, RMS {rms * 1000:.1f} µm")
        ax.grid(alpha=0.25)
        fig.tight_layout()
        fig.savefig(f"{out}_contour.png", dpi=150)
        plt.close(fig)
        np.savetxt(f"{out}_contour.csv", np.column_stack([time, contour, tracking]),
                   delimiter=",", fmt="%.6f",
                   header="t,contour_error_mm,tracking_error_mm", comments="")
    print(f"Figures: {out}_*.png")
