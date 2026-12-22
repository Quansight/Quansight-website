import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from protocol import llc_bytes, summarize

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
OUT = os.path.join(HERE, "results_v4.json")
MIN_P, MAX_P, TARGET, CHEAP_S = 6, 10, 0.02, 30

TOPO = json.load(open(os.path.join(HERE, "topology.json")))
GROUPS, SIB = TOPO["l3_groups"], TOPO["sibling_offset"]
CORES = [g[i] for i in range(max(map(len, GROUPS))) for g in GROUPS if i < len(g)]
ORDER = CORES + [c + SIB for c in CORES]


def cpus(t):
    return ORDER[:t]


res = json.load(open(OUT)) if os.path.exists(OUT) else {}
res["meta"] = {"llc_bytes_reported": llc_bytes(), "nproc": os.cpu_count(), "topology": TOPO, "cpu_order": ORDER,
               "protocol": {"min_processes": MIN_P, "max_processes": MAX_P, "target_ci95_rel_halfwidth": TARGET,
                            "extra_processes_only_if_process_under_s": CHEAP_S}}
try:
    res["meta"]["cpu"] = next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
except StopIteration:
    pass


def save():
    json.dump(res, open(OUT + ".tmp", "w"), indent=1)
    os.replace(OUT + ".tmp", OUT)


def run_proc(cmd, env):
    p = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, **env), cwd=HERE)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
    if not line:
        raise RuntimeError(" ".join(cmd) + "\n" + p.stderr[-2000:])
    return json.loads(line[7:])


def adaptive(key, make_cmd, env, values_of=lambda raws: {"s": [r["process_median_s"] for r in raws]}):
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
    res[key] = {"complete": True, "summary": summ, "raw": raws, "env": env, "wall_s": time.time() - t0}
    save()
    print(key, {k: (round(v["median"], 5), round(v.get("ci95_rel_halfwidth", -1) * 100, 2)) for k, v in summ.items()},
          flush=True)


def pin(t):
    return ["taskset", "-c", ",".join(map(str, cpus(t)))]


adaptive("plain_loop/1024", lambda p: pin(1) + [PY, "-I", "-c",
         "import json,subprocess;o=subprocess.run(['./plain_loop','1024','1'],capture_output=True,"
         "text=True).stdout.split();print('RESULT '+json.dumps({'process_median_s':float(o[1])}))"],
         {"OPENBLAS_NUM_THREADS": "1"})


def mm(lib, n, t, tier=None):
    if lib == "quad":
        env = {"QBLAS_DISPATCH": tier, "OMP_PROC_BIND": "true", "OPENBLAS_NUM_THREADS": "1"}
    else:
        env = {"OPENBLAS_NUM_THREADS": str(t)}
    key = f"mm/{lib}{'/' + tier if tier else ''}/n{n}/t{t}"
    adaptive(key, lambda p: pin(t) + [PY, "-I", "mm_worker.py", lib, str(n), str(t), str(p)], env)


for tier in ("generic", "sse2", "avx2", "avx512"):
    mm("quad", 1024, 1, tier)
for tier in ("avx2", "avx512"):
    for t in (2, 4, 8, 16, 24, 32, 40, 48, 64, 96):
        mm("quad", 1024, t, tier)
for tier in ("avx2", "avx512"):
    for n in (256, 512, 2048, 4096, 8192):
        mm("quad", n, 96, tier)
for n in (1024, 4096):
    for t in (1, 2, 4, 8, 16, 24, 32, 40, 48, 64, 96):
        mm("f64", n, t)
for n in (256, 512, 2048, 8192):
    mm("f64", n, 64)
mm("f64", 8192, 1)
mm("f64", 8192, 48)

for tier in ("avx2", "avx512"):
    for t in (1, 2, 4, 8, 16, 24, 32, 40, 48, 64):
        mm("quad", 2048, t, tier)
for t in (1, 2, 4, 8, 16, 24, 32, 40, 48, 96):
    mm("f64", 2048, t)

OPS = ["add", "multiply", "divide", "sqrt", "exp", "log", "sin"]
for name, extra in (("float64", {}), ("float64_simd_off", {"NPY_DISABLE_CPU_FEATURES": "X86_V3 X86_V4 AVX512_ICL"})):
    adaptive(f"ufunc/{name}", lambda p: pin(1) + [PY, "-I", "ufunc_worker.py", "float64", str(p), "30"],
             dict({"OPENBLAS_NUM_THREADS": "1"}, **extra),
             lambda raws: {op: [r["process_median_ns"][op] for r in raws] for op in OPS})

adaptive("ufunc/mpmath_1M", lambda p: pin(1) + [PY, "-I", "ufunc_worker.py", "mpmath", str(p), "10"],
         {"OPENBLAS_NUM_THREADS": "1"},
         lambda raws: {op: [r["process_median_ns"][op] for r in raws] for op in OPS})

by_seed = {}
for k, v in res.items():
    if k.startswith("mm/quad/") and k.endswith("/n1024/t1"):
        for r in v["raw"]:
            by_seed.setdefault(r["seed"], {})[k] = r["hash_set0"]
res["hashes_1024_t1_by_seed"] = by_seed
res["bit_identical_tiers"] = all(len(set(h.values())) == 1 and len(h) == 4 for h in by_seed.values())
save()
print("ALLDONE", flush=True)
