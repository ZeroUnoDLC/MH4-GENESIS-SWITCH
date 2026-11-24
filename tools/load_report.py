"""Atribuye los tirones de una corrida con --perf (S3-07).

Lee el log de nxlink del híbrido. Cada línea `perf` abre una ventana (~1 s), seguida de:
- `mh4g-ft`: los intervalos de los cuadros del juego, en unidades de 10 us (S3-03);
- `mh4g-load`: llamadas/ms del caché de texturas en el hilo de GPU (val, up, dl, new; `kib`,
  `stage`, `dec` y `max` de las subidas) y de las esperas del hilo de emulación al de GPU (sync);
- `mh4g-pt`: VBlanks presentados y los huecos de más de 25 ms entre ellos, en ms;
- `mh4g-svc`: cada SVC que ocupó al host 4 ms o más, con el servicio y el comando si es IPC.

Lista las ventanas con un tirón (un cuadro del juego o un hueco de presentación de más de
--umbral ms) con lo que pasó en ellas, y suma cada causa dentro y fuera de los tirones.
"""

import argparse
import collections
import re
import sys

# name=value o name=llamadas/ms
LOAD_RE = re.compile(r"(\w+)=([\d.]+)(?:/([\d.]+))?")


def windows(path):
    """Una ventana por línea perf: sus campos, cuadros, carga, huecos y SVC lentos."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as source:
        for line in source:
            words = line.split()
            if not words:
                continue
            if words[0] == "perf":
                fields = dict(w.split("=", 1) for w in words[1:] if "=" in w)
                out.append({"perf": {k: float(v.rstrip("%")) for k, v in fields.items()},
                            "ft": [], "load": {}, "pt": [], "svc": []})
            elif not out:
                continue
            elif words[0] == "mh4g-ft":
                out[-1]["ft"] += [int(v) / 100 for v in words[1:] if v.isdigit()]
            elif words[0] == "mh4g-load":
                # (llamadas, ms) para val, up, dl, new y sync; (valor, 0) para kib, stage, dec, max
                for name, first, ms in LOAD_RE.findall(line):
                    out[-1]["load"][name] = (float(first), float(ms) if ms else 0.0)
            elif words[0] == "mh4g-pt":
                out[-1]["pt"] += [float(v) for v in words[1:] if "=" not in v]
            elif words[0] == "mh4g-svc" and "id=" in line:
                fields = dict(w.split("=", 1) for w in words[1:5])
                name = line.split("name=", 1)[1].strip() if "name=" in line else "-"
                out[-1]["svc"].append((fields.get("id", "?"), float(fields.get("ms", 0)),
                                       fields.get("cmd", "?"), name))
    return out


def causes(window):
    """Los ms de cada causa en la ventana."""
    load = window["load"]
    found = collections.Counter()
    for key in ("val", "up", "dl", "new", "sync"):
        if key in load:
            found[f"gpu:{key}"] += load[key][1]
    for key in ("stage", "dec"):  # partes de up
        if key in load:
            found[f"gpu:up.{key}"] += load[key][0]
    for svc_id, ms, cmd, name in window["svc"]:
        label = f"svc:{svc_id}" + (f" {name} cmd={cmd}" if svc_id == "0x32" else "")
        found[label] += ms
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("log", help="log de nxlink de una corrida con --perf")
    parser.add_argument("--umbral", type=float, default=100.0, help="ms de un tirón (100)")
    parser.add_argument("--perf", nargs=2, type=int, metavar=("A", "B"),
                        help="sólo las ventanas A..B-1 (contadas desde 0)")
    args = parser.parse_args()
    try:
        all_windows = windows(args.log)
    except OSError as error:
        parser.exit(2, f"{args.log}: {error}\n")
    first, last = args.perf if args.perf else (0, len(all_windows))
    inside, outside = collections.Counter(), collections.Counter()
    hitches = 0
    for index in range(first, min(last, len(all_windows))):
        window = all_windows[index]
        worst_ft = max(window["ft"], default=0.0)
        worst_pt = max(window["pt"], default=0.0)
        found = causes(window)
        if max(worst_ft, worst_pt) <= args.umbral:
            outside.update(found)
            continue
        hitches += 1
        inside.update(found)
        perf, load = window["perf"], window["load"]
        def get(key, part):
            return load.get(key, (0.0, 0.0))[part]

        print(f"[{index}] clk={perf.get('clk', 0):.0f} res={perf.get('res', 0):.0f} "
              f"speed={perf.get('speed', 0):.0f}% cuadro_max={worst_ft:.0f}ms "
              f"huecos={[round(g) for g in window['pt'] if g > args.umbral]} "
              f"cpu={perf.get('cpu_ms', 0):.1f} svc={perf.get('svc_ms', 0):.1f} "
              f"ipc={perf.get('ipc_ms', 0):.1f} ms/VBlank")
        print(f"      gpu ms: val={get('val', 1):.0f} up={get('up', 1):.0f} "
              f"({get('up', 0):.0f} subidas, {get('kib', 0):.0f} KiB, staging {get('stage', 0):.0f}, "
              f"decodificar {get('dec', 0):.0f}, la mayor {get('max', 0):.0f}) "
              f"dl={get('dl', 1):.0f} new={get('new', 1):.0f} sync={get('sync', 1):.0f}")
        for svc_id, ms, cmd, name in sorted(window["svc"], key=lambda s: -s[1])[:5]:
            print(f"      svc {svc_id} {ms:.0f} ms cmd={cmd} {name}")
    print(f"\n{hitches} ventanas con tirón (> {args.umbral:.0f} ms).")
    print("ms por causa, en ventanas con tirón | sin tirón:")
    for label, ms in sorted((inside + outside).items(), key=lambda item: -inside[item[0]]):
        print(f"  {label:50} {inside[label]:9.0f} | {outside[label]:9.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
