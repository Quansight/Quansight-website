import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocol import llc_bytes, summarize

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
OUT = os.path.join(HERE, "results_v3.json")
MIN_P, MAX_P, TARGET, CHEAP_S = 6, 10, 0.02, 30
UFUNC_SAMPLES = 30
PIN = ["taskset", "-c", "2"]

res = json.load(open(OUT)) if os.path.exists(OUT) else {}
res["meta"] = {"llc_bytes": llc_bytes(), "nproc": os.cpu_count(), "protocol": {
    "min_processes": MIN_P, "max_processes": MAX_P, "target_ci95_rel_halfwidth": TARGET,
    "extra_processes_only_if_process_under_s": CHEAP_S, "ufunc_samples_per_process": UFUNC_SAMPLES}}
try:
    res["meta"]["cpu"] = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
except StopIteration:
    pass


def save():
    json.dump(res, open(OUT + ".tmp", "w"), indent=1)
    os.replace(OUT + ".tmp", OUT)


def run_proc(cmd, env=None):
    p = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, **(env or {})), cwd=HERE)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
    if not line:
        raise RuntimeError(" ".join(cmd) + "\n" + p.stderr[-2000:])
    return json.loads(line[7:])


def adaptive(key, make_cmd, values_of, env=None):
    if key in res and res[key].get("complete"):
        print("skip", key, flush=True)
        return
    raws, t0 = [], time.time()
    while True:
        s = time.time()
        raws.append(run_proc(make_cmd(len(raws)), env))
        per = time.time() - s
        if len(raws) >= MIN_P:
            summ = {k: summarize(v) for k, v in values_of(raws).items()}
            worst = max(x.get("ci95_rel_halfwidth", 1) for x in summ.values())
            if worst <= TARGET or len(raws) >= MAX_P or per > CHEAP_S:
                break
    res[key] = {"complete": True, "summary": summ, "raw": raws, "wall_s": time.time() - t0}
    save()
    print(key, {k: (round(v["median"], 4), round(v.get("ci95_rel_halfwidth", -1) * 100, 2)) for k, v in summ.items()},
          flush=True)


OPS = ["add", "multiply", "divide", "sqrt", "exp", "log", "sin"]
for kind in ("float64", "sleef", "longdouble", "mpmath"):
    adaptive(f"ufunc/{kind}", lambda p, k=kind: PIN + [PY, "-I", "ufunc_worker.py", k, str(p), str(UFUNC_SAMPLES)],
             lambda raws: {op: [r["process_median_ns"][op] for r in raws] for op in OPS})


def plain(p):
    return [PY, "-I", "-c", "import json,subprocess;o=subprocess.run(['./plain_loop','1024','1'],capture_output=True,"
            "text=True).stdout.split();print('RESULT '+json.dumps({'process_median_s':float(o[1])}))"]


adaptive("plain_loop/1024", plain, lambda raws: {"s": [r["process_median_s"] for r in raws]})


def mm(lib, n, t, tier=None):
    env = {"QBLAS_DISPATCH": tier} if tier else {}
    if lib == "f64":
        env["OPENBLAS_NUM_THREADS"] = str(t)
    key = f"mm/{lib}{'/' + tier if tier else ''}/n{n}/t{t}"
    adaptive(key, lambda p: [PY, "-I", "mm_worker.py", lib, str(n), str(t), str(p)],
             lambda raws: {"s": [r["process_median_s"] for r in raws]}, env)


for tier in ("generic", "sse2", "avx2", "avx512"):
    mm("quad", 1024, 1, tier)
for tier in ("avx2", "avx512"):
    for t in (2, 4, 8, 16, 32, 48, 64, 96):
        mm("quad", 1024, t, tier)
for tier in ("avx2", "avx512"):
    for n in (256, 512, 2048, 4096, 8192):
        mm("quad", n, 96, tier)
for n in (1024, 4096):
    for t in (1, 2, 4, 8, 16, 32, 48, 64, 96):
        mm("f64", n, t)
for n in (256, 512, 2048, 8192):
    mm("f64", n, 64)
mm("f64", 8192, 1)

by_seed = {}
for k, v in res.items():
    if k.startswith("mm/quad/") and k.endswith("/n1024/t1"):
        for r in v["raw"]:
            by_seed.setdefault(r["seed"], {})[k] = r["hash_set0"]
res["hashes_1024_t1_by_seed"] = by_seed
res["bit_identical_tiers"] = all(len(set(h.values())) == 1 and len(h) == 4 for h in by_seed.values())
save()
print("ALLDONE", flush=True)
