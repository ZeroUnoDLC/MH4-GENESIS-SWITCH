"""Resume los intervalos entre fotogramas de juego consecutivos.

Dos entradas:
- un CSV con una columna frame_ms (E04);
- desde S3-03, el log de nxlink de una corrida con --perf (--log): las líneas `mh4g-ft` que el
  híbrido imprime tras cada línea `perf`, con los intervalos en unidades de 10 us. --perf A B
  toma sólo las que siguen a las líneas perf A..B-1 (contadas desde 0), para separar escenas y
  cargas, según la sección 19 del plan.
"""

import argparse
import csv
import math
import statistics
import sys


def summarize(intervals):
    ordered = sorted(intervals)
    if not ordered or any(not math.isfinite(ms) or ms <= 0 for ms in ordered):
        raise ValueError("se necesitan intervalos finitos mayores que cero")
    count = len(ordered)
    return {
        "frames": count,
        "fps_media": 1000 / statistics.mean(ordered),
        "fps_min_instantaneo": 1000 / ordered[-1],
        **{f"p{p}_ms": ordered[math.ceil(count * p / 100) - 1] for p in (50, 95, 99)},
        "max_ms": ordered[-1],
        "intervalos_mayores_50_ms": sum(ms > 50 for ms in ordered),
    }


def log_intervals(path, first=None, last=None):
    """Intervalos en ms de las líneas mh4g-ft que siguen a las líneas perf [first, last)."""
    intervals = []
    perf = -1
    with open(path, encoding="utf-8", errors="replace") as source:
        for line in source:
            if line.startswith("perf "):
                perf += 1
            elif line.startswith("mh4g-ft") and perf >= 0:
                if (first is None or perf >= first) and (last is None or perf < last):
                    intervals.extend(int(v) / 100 for v in line.split()[1:] if v.isdigit())
    return intervals


def csv_intervals(path):
    with open(path, newline="", encoding="utf-8-sig") as source:
        rows = csv.DictReader(source)
        if "frame_ms" not in (rows.fieldnames or []):
            raise ValueError("falta la columna frame_ms")
        return [float(row["frame_ms"]) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("entrada", help="CSV con frame_ms, o con --log el log de nxlink")
    parser.add_argument("--log", action="store_true", help="la entrada es un log con mh4g-ft")
    parser.add_argument("--perf", nargs=2, type=int, metavar=("A", "B"),
                        help="con --log, sólo tras las líneas perf A..B-1")
    args = parser.parse_args()
    try:
        if args.log:
            first, last = args.perf if args.perf else (None, None)
            result = summarize(log_intervals(args.entrada, first, last))
        else:
            result = summarize(csv_intervals(args.entrada))
    except (OSError, ValueError, TypeError, csv.Error) as error:
        parser.exit(2, f"{args.entrada}: {error}\n")
    for key, value in result.items():
        print(f"{key}={value:.3f}" if isinstance(value, float) else f"{key}={value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
