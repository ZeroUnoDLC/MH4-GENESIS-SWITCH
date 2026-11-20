"""Resume un CSV de intervalos entre fotogramas de juego consecutivos."""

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", help="archivo con una columna frame_ms en milisegundos")
    args = parser.parse_args()
    try:
        with open(args.csv, newline="", encoding="utf-8-sig") as source:
            rows = csv.DictReader(source)
            if "frame_ms" not in (rows.fieldnames or []):
                raise ValueError("falta la columna frame_ms")
            result = summarize(float(row["frame_ms"]) for row in rows)
    except (OSError, ValueError, TypeError, csv.Error) as error:
        parser.exit(2, f"{args.csv}: {error}\n")
    for key, value in result.items():
        print(f"{key}={value:.3f}" if isinstance(value, float) else f"{key}={value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
