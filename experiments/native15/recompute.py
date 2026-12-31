"""Recalculate the NativeAPI experiment from numeric per-read counters (Python 3)."""
import csv
from pathlib import Path
from statistics import median


def require(condition, label):
    if not condition:
        raise ValueError(label)


def summarize(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = [{k: v if k in ("trial", "mode", "route") else float(v)
                 for k, v in row.items() if v != ""} for row in csv.DictReader(stream)]
    require(len(rows) == 64, "sample size")
    for trial, candidate in (("AB", "B"), ("AC", "C")):
        subset = [r for r in rows if r["trial"] == trial]
        require(sorted(r["startPage"] for r in subset) == list(range(1, 257, 8)), "pages")
        for r in subset:
            require(r["section"] == sum(r[k] for k in ("split", "pack", "callMs", "unpack", "restore")), "timing")
            require(r["readMs"] == r["outside"] + r["section"], "total")
            expected = sum(r[k] for k in ("inCopy", "parse", "work", "serialize", "outCopy"))
            require(abs(r["nativeMs"] * 1000 - expected) < 0.01, "native counters")
            require(r["nTexts"] - r["processed"] == 24760 and not r["emptyCount"], "corpus")
            require(r["excluded"] == (24760 if r["route"] == "B" else 0), "filter location")
        for mode in ("plain", "snap"):
            pair = {}
            for route in ("A", candidate):
                group = sorted((r for r in subset if r["route"] == route and r["mode"] == mode),
                               key=lambda r: r["run"])
                require([r["run"] for r in group] == list(range(8)), "rounds")
                pair[route] = group[1:7]
            base, test = pair["A"], pair[candidate]
            require(sum(a["startPage"] < b["startPage"] for a, b in zip(base, test)) == 3, "order")
            require(all(a["comMs"] == b["comMs"] and a["processed"] == b["processed"]
                        for a, b in zip(base, test)), "paired controls")
            for route in pair:
                result = {k: median(r[k] for r in pair[route]) for k in pair[route][0]
                          if k not in ("trial", "mode", "route", "run", "startPage")}
                probe = next(r for r in subset if r["mode"] == mode and r["route"] == route and r["run"] == 7)
                result["probeMs"] = probe["both"]
                result["ratio"] = result["readMs"] / result["comMs"]
                result["gain"] = 100 * (1 - result["readMs"] / median(r["readMs"] for r in base))
                result["wins"] = sum(a["readMs"] > b["readMs"] for a, b in zip(base, pair[route]))
                yield trial, mode, route, result


if __name__ == "__main__":
    for series, mode, route, s in summarize(Path(__file__).with_name("timings.csv")):
        print(f"{series} {mode:5} {route} {s['readMs']:6.1f} ms  {s['gain']:5.1f}%  "
              f"COM {s['comMs']:5.1f} ms  x{s['ratio']:.2f}  probe {s['probeMs']:.3f} ms")
