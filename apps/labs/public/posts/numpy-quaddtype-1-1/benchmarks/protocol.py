import glob
import math
import time
from statistics import mean, median, stdev


def llc_bytes():
    seen = {}
    for d in glob.glob("/sys/devices/system/cpu/cpu*/cache/index3"):
        try:
            cpus = open(f"{d}/shared_cpu_list").read().strip()
            size = open(f"{d}/size").read().strip()
        except OSError:
            continue
        mult = {"K": 1 << 10, "M": 1 << 20, "G": 1 << 30}.get(size[-1], 1)
        seen[cpus] = int(size.rstrip("KMG")) * mult
    return sum(seen.values()) or 512 << 20


def rotation_sets(set_bytes, factor=4):
    return max(2, math.ceil(factor * llc_bytes() / set_bytes))


def timed(fn):
    s = time.perf_counter()
    fn()
    return time.perf_counter() - s


def median_ci(xs, conf=0.95):
    x = sorted(xs)
    n = len(x)
    alpha, cdf, j = 1 - conf, 0.0, 0
    for k in range(n + 1):
        p = math.comb(n, k) / 2 ** n
        if cdf + p > alpha / 2:
            break
        cdf += p
        j = k + 1
    if j < 1:
        return None
    return x[j - 1], x[n - j]


def summarize(per_process):
    med = median(per_process)
    ci = median_ci(per_process)
    out = {"n_processes": len(per_process), "median": med, "mean": mean(per_process),
           "std": stdev(per_process) if len(per_process) > 1 else 0.0, "min": min(per_process),
           "max": max(per_process), "per_process": per_process}
    if ci:
        out["ci95"] = list(ci)
        out["ci95_rel_halfwidth"] = max(med - ci[0], ci[1] - med) / med
    return out
