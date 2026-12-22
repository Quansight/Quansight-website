# Benchmark scripts for the NumPy QuadDType 1.1 blog post

These are the scripts behind every number in the post's Performance and Accuracy sections.
All results come from one cloud VM with an AMD EPYC 9655 (48 cores, 2 hardware threads each),
using the PyPI wheels of NumPy 2.5.3 and numpy-quaddtype 1.1.0, plus mpmath 1.4.1.

```bash
python3 -m venv .venv
.venv/bin/pip install "numpy==2.5.3" "numpy-quaddtype==1.1.0" "mpmath==1.4.1"
```

## Which script makes which figure

| Figure | Script | Notes |
| --- | --- | --- |
| 3, elementwise ufuncs | `run_v3.py` (float64 and quad), `run_v4.py` (mpmath) | Both start `ufunc_worker.py` processes pinned to one CPU. |
| 4, matmul tiers | `run_v4.py` | Quad products run in `mm_worker.py`, the plain loop is `plain_loop.c`. |
| 5, thread scaling | `run_v4.py` | 2048 × 2048 products on 1 to 96 threads, pinned with `topology.json`. |
| 6, accuracy | `accuracy.py` | `.venv/bin/python -I accuracy.py acc.json` |

## Running the performance benchmarks

1. Build the plain loop against SLEEF with quad support, linked statically, for example
   `gcc -O2 plain_loop.c -I$SLEEF/include $SLEEF/lib/libsleefquad.a -lm -o plain_loop`.
2. Measure the machine's topology with `topo_probe.c` (`gcc -O2 -pthread topo_probe.c -o topo_probe`)
   and write it to `topology.json`. The file here is the one from our VM.
3. Run `.venv/bin/python -I run_v3.py` and `.venv/bin/python -I run_v4.py`. They write
   `results_v3.json` and `results_v4.json`, and they resume where they stopped.

## Protocol

- Every configuration runs in at least 6 fresh processes, and up to 10 until the 95% confidence
  interval of the median is within 2%. Each process uses its own seed.
- Inputs rotate through enough copies to exceed 4 times the last-level cache, so every timed call
  reads from memory. Outputs are preallocated, and each process warms up before timing.
- The reported value is the median over processes, with a distribution-free 95% confidence interval.
- Threads are pinned with `taskset`, one per physical core first, spread across the L3 groups, and
  SMT siblings only beyond 48 threads.
- For each seed, the one-thread generic, SSE2, AVX2 and AVX-512 QBLAS results must be bit-identical.
