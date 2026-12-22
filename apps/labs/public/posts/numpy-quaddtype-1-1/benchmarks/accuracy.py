import json
import math
import sys
from fractions import Fraction
from statistics import median

import numpy as np
from numpy_quaddtype import QuadPrecDType

OUT = sys.argv[1]
N, SAMPLES = 64, 10
SLEEF = QuadPrecDType("sleef")


def exact_dot(x, y):
    return sum((Fraction(float(a)) * Fraction(float(b)) for a, b in zip(x, y)), Fraction(0))


def gendot(n, cond, r):
    # Ogita, Rump, Oishi, "Accurate sum and dot product", SIAM J. Sci. Comput. 26(6), 2005, Algorithm 6.1
    n2 = n // 2
    b = math.log2(cond)
    x = np.empty(n)
    y = np.empty(n)
    e = np.rint(r.random(n2) * b / 2).astype(int)
    e[0] = round(b / 2) + 1
    e[-1] = 0
    x[:n2] = (2 * r.random(n2) - 1) * 2.0 ** e
    y[:n2] = (2 * r.random(n2) - 1) * 2.0 ** e
    e = np.rint(np.linspace(b / 2, 0, n - n2)).astype(int)
    for i in range(n2, n):
        x[i] = (2 * r.random() - 1) * 2.0 ** e[i - n2]
        y[i] = float(((2 * r.random() - 1) * 2.0 ** e[i - n2] - exact_dot(x[:i], y[:i])) / Fraction(x[i]))
    p = r.permutation(n)
    return x[p], y[p]


def digits(approx, exact):
    err = abs((approx - exact) / exact)
    if err == 0:
        return 34.0
    return max(0.0, min(34.0, -math.log10(float(err))))


r = np.random.default_rng(42)
rows = []
for k in range(2, 46, 2):
    pts = {"float64": [], "longdouble": [], "quad": [], "cond": []}
    while len(pts["cond"]) < SAMPLES:
        x, y = gendot(N, 10.0 ** k, r)
        ex = exact_dot(x, y)
        if ex == 0:
            continue
        cond = 2 * exact_dot(np.abs(x), np.abs(y)) / abs(ex)
        f64 = Fraction(float(np.dot(x, y)))
        ld = Fraction(*np.dot(x.astype(np.longdouble), y.astype(np.longdouble)).as_integer_ratio())
        q = Fraction(*np.vecdot(x.astype(SLEEF), y.astype(SLEEF)).as_integer_ratio())
        pts["cond"].append(float(cond))
        pts["float64"].append(digits(f64, ex))
        pts["longdouble"].append(digits(ld, ex))
        pts["quad"].append(digits(q, ex))
    row = {"target": 10.0 ** k, "cond_median": median(pts["cond"]),
           **{f: median(pts[f]) for f in ("float64", "longdouble", "quad")}, "samples": pts}
    rows.append(row)
    print(k, f"{row['cond_median']:.1e}", round(row["float64"], 1), round(row["longdouble"], 1),
          round(row["quad"], 1), flush=True)
json.dump({"n": N, "samples": SAMPLES, "rows": rows}, open(OUT, "w"), indent=1)
print("DONE")
