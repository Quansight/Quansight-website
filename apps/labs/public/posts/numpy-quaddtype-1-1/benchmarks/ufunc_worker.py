import os
import itertools
import json
import sys
from statistics import median

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocol import llc_bytes, rotation_sets, timed

KIND, SEED, SAMPLES = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
N, WARMUP = 1_000_000, 3
OPS = ["add", "multiply", "divide", "sqrt", "exp", "log", "sin"]


def inputs(i, n):
    rng = np.random.default_rng([SEED, i])
    return rng.uniform(0.5, 2.0, n), rng.uniform(0.5, 2.0, n)


from numpy._core._multiarray_umath import __cpu_dispatch__, __cpu_features__

res = {"kind": KIND, "seed": SEED, "n": N, "numpy": np.__version__, "samples_ns": {},
       "simd_enabled": [f for f in __cpu_dispatch__ if __cpu_features__.get(f)]}
if KIND == "mpmath":
    import tracemalloc
    import mpmath
    mpmath.mp.prec = 113

    def mp_set(i):
        x, y = inputs(i, N)
        return (np.array([mpmath.mpf(v) for v in x], dtype=object),
                np.array([mpmath.mpf(v) for v in y], dtype=object))

    tracemalloc.start()
    first = mp_set(0)
    set_bytes = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    K = rotation_sets(set_bytes)
    sets = [first] + [mp_set(i) for i in range(1, K)]
    res.update(mpmath=mpmath.__version__, rotation_sets=K, rotation_bytes=set_bytes * K, llc_bytes=llc_bytes())
    fns = {"add": lambda a, b: a + b, "multiply": lambda a, b: a * b, "divide": lambda a, b: a / b,
           "sqrt": lambda a, b: [mpmath.sqrt(v) for v in a], "exp": lambda a, b: [mpmath.exp(v) for v in a],
           "log": lambda a, b: [mpmath.log(v) for v in a], "sin": lambda a, b: [mpmath.sin(v) for v in a]}
    it = itertools.cycle(sets)
    for op in OPS:
        f = fns[op]
        for _ in range(WARMUP):
            f(*next(it))
        res["samples_ns"][op] = [timed(lambda s=next(it): f(*s)) / N * 1e9 for _ in range(SAMPLES)]
else:
    if KIND == "float64":
        dt = np.dtype(np.float64)
    else:
        from numpy_quaddtype import QuadPrecDType
        dt = QuadPrecDType(KIND)
    K = rotation_sets(3 * N * dt.itemsize)
    sets = []
    for i in range(K):
        x, y = inputs(i, N)
        sets.append((x.astype(dt), y.astype(dt), x.astype(dt)))
    res.update(rotation_sets=K, rotation_bytes=3 * N * dt.itemsize * K, llc_bytes=llc_bytes())
    fns = {"add": lambda a, b, o: np.add(a, b, out=o), "multiply": lambda a, b, o: np.multiply(a, b, out=o),
           "divide": lambda a, b, o: np.divide(a, b, out=o), "sqrt": lambda a, b, o: np.sqrt(a, out=o),
           "exp": lambda a, b, o: np.exp(a, out=o), "log": lambda a, b, o: np.log(a, out=o),
           "sin": lambda a, b, o: np.sin(a, out=o)}
    it = itertools.cycle(sets)
    for op in OPS:
        f = fns[op]
        for _ in range(WARMUP):
            f(*next(it))
        res["samples_ns"][op] = [timed(lambda s=next(it): f(*s)) / N * 1e9 for _ in range(SAMPLES)]
res["process_median_ns"] = {op: median(v) for op, v in res["samples_ns"].items()}
print("RESULT " + json.dumps(res), flush=True)
