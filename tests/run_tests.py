"""Build and run the host tests. Needs gcc or clang on PATH, or `pip install ziglang`.
Usage: python tests/run_tests.py [test_name ...]

Each source is compiled once, in parallel, and cached in build/host by content."""
import concurrent.futures as cf
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "host"
DIRS = ["common", "control/core", "measure/core", "hmi/core"]
CORE = [p for d in DIRS for p in sorted((ROOT / d).glob("*.c"))]
INC = [f"-I{ROOT / d}" for d in DIRS + ["tests"]]
CC = next(([c] for c in ("gcc", "clang") if shutil.which(c)), [sys.executable, "-m", "ziglang", "cc"])
FLAGS = ["-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", "-Wconversion", "-Wno-sign-conversion",
         "-Wno-float-conversion", "-fsanitize=undefined", "-fno-sanitize-recover=undefined"]
if CC != ["gcc"]:
    FLAGS += ["-Wno-implicit-int-float-conversion", "-fno-sanitize=function"]
JOBS = max(1, min(4, (os.cpu_count() or 2) - 2))
HEADERS = b"".join(p.read_bytes() for d in DIRS + ["tests"] for p in sorted((ROOT / d).glob("*.h")))


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


def compile_one(src):
    key = hashlib.sha1(HEADERS + src.read_bytes() + repr(CC + FLAGS).encode()).hexdigest()[:16]
    obj = OUT / f"{src.stem}-{key}.o"
    if not obj.exists():
        tmp = obj.with_suffix(".tmp.o")
        r = run(CC + FLAGS + INC + ["-c", src, "-o", tmp])
        if r.returncode:
            return obj, r.stderr[-5000:]
        tmp.replace(obj)
    return obj, ""


def test_one(job):
    name, objs = job
    exe = OUT / f"{name}.exe"
    r = run(CC + ["-fsanitize=undefined"] + objs + ["-o", exe, "-lm"])
    if r.returncode:
        return name, False, r.stderr[-5000:]
    t = time.time()
    try:
        r = run([exe], timeout=90, cwd=OUT)
    except subprocess.TimeoutExpired:
        return name, False, "timed out"
    return name, r.returncode == 0, (r.stdout + r.stderr)[-6000:] + f"({time.time() - t:.1f} s)"


OUT.mkdir(parents=True, exist_ok=True)
tests = [p for p in sorted((ROOT / "tests").glob("test_*.c")) if len(sys.argv) < 2 or p.stem in sys.argv[1:]]
with cf.ThreadPoolExecutor(JOBS) as ex:
    built = list(ex.map(compile_one, tests + CORE))
    errors = [e for _, e in built if e]
    if errors:
        sys.exit("\n".join(errors))
    core = [o for o, _ in built[len(tests):]]
    results = list(ex.map(test_one, [(t.stem, [built[i][0]] + core) for i, t in enumerate(tests)]))
for name, ok, text in results:
    print(f"=== {name}: {'PASS' if ok else 'FAIL'}\n{text}")
sys.exit(not all(ok for _, ok, _ in results))
