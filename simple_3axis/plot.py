"""Draw field results from log.csv or identify the three motors."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ident_3axis import identify
from plot_xy import read_result
from plot_3axis import render

if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["ident"]:
            identify("log.csv")
        elif not sys.argv[1:]:
            log, mode, _ = read_result("log.csv")
            render(log, mode, "log.csv", "path.csv" if mode == "pos" else None, "result")
        else:
            raise ValueError("Usage: python3 plot.py [ident]")
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
