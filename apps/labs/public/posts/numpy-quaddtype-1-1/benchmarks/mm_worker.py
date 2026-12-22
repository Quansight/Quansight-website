import ctypes
import glob
import hashlib
import itertools
import time
import json
import os
import sys
from statistics import median

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocol import llc_bytes, rotation_sets, timed

LIB, N, THREADS, SEED = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
MIN_SAMPLE_S = 0.1
res = {"lib": LIB, "n": N, "threads": THREADS, "seed": SEED, "numpy": np.__version__,
       "affinity": sorted(os.sched_getaffinity(0))}

if LIB == "quad":
    import numpy_quaddtype as nq
    from numpy_quaddtype import QuadPrecDType
    dt = QuadPrecDType()
    nq.set_num_threads(THREADS)
    res["qblas"] = nq.get_quadblas_version()
    res["qblas_threads"] = nq.get_num_threads()
else:
    dt = np.dtype(np.float64)
    ob = ctypes.CDLL(glob.glob(os.path.join(os.path.dirname(np.__file__), "..", "numpy.libs",
                                            "libscipy_openblas64*.so"))[0])
    ob.scipy_openblas_get_num_threads64_.restype = ctypes.c_int
    ob.scipy_openblas_get_corename64_.restype = ctypes.c_char_p
    res["openblas_threads"] = ob.scipy_openblas_get_num_threads64_()
    res["openblas_core"] = ob.scipy_openblas_get_corename64_().decode()
    cpus = sorted(os.sched_getaffinity(0))
    tids = sorted(int(t) for t in os.listdir("/proc/self/task"))
    for i, tid in enumerate(tids):
        os.sched_setaffinity(tid, {cpus[i % len(cpus)]})
    res["bound_threads"] = len(tids)

K = rotation_sets(3 * N * N * dt.itemsize)
sets = []
for i in range(K):
    rng = np.random.default_rng([SEED, i])
    a = rng.uniform(-1, 1, (N, N)).astype(dt)
    b = rng.uniform(-1, 1, (N, N)).astype(dt)
    sets.append((a, b, a.copy()))
res.update(rotation_sets=K, rotation_bytes=3 * N * N * dt.itemsize * K, llc_bytes=llc_bytes())

a, b, c = sets[0]
warm = timed(lambda: np.matmul(a, b, out=c))
res["warmup_s"] = warm
res["hash_set0"] = hashlib.sha256(c.tobytes()).hexdigest()
samples = 1 if warm > 10 else (3 if warm > 1 else 10)
nxt = itertools.cycle(sets[1:])


def run(loops):
    s = time.perf_counter()
    for _ in range(loops):
        a, b, c = next(nxt)
        np.matmul(a, b, out=c)
    return (time.perf_counter() - s) / loops


loops = 1
while loops * run(loops) < MIN_SAMPLE_S:
    loops *= 2
run(loops)
ts = [run(loops) for _ in range(samples)]
res["loops_per_sample"] = loops
res["samples_s"] = ts
res["process_median_s"] = median(ts)
print("RESULT " + json.dumps(res), flush=True)
