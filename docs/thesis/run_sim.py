"""Builds the simulation from the product sources and runs all jobs of jobs.txt.
Usage: run_sim.py <result folder>      Needs: pip install ziglang. Takes a few minutes."""
import concurrent.futures as cf, os, pathlib, subprocess, sys

R = pathlib.Path(__file__).resolve().parents[2]
O = pathlib.Path(sys.argv[1]).resolve(); O.mkdir(parents=True, exist_ok=True)
D = ["common", "control/core", "measure/core", "hmi/core"]
SRC = [R / "docs/thesis/sim.c"] + [p for d in D[:3] for p in sorted((R / d).glob("*.c"))] + [R / "hmi/core/hmi_link.c"]


def cc(name, extra): subprocess.run([sys.executable, "-m", "ziglang", "cc", "-std=c99", "-O2", *extra, *[f"-I{R / d}" for d in D], *map(str, SRC), "-o", str(O / name)], check=True)


def job(l):
    a = l.split(); old = a[0].startswith("out=old_")
    r = subprocess.run([str(O / ("sim_old.exe" if old else "sim.exe")), *a], cwd=O, capture_output=True, text=True)
    return a[0] + " :: " + " ; ".join(r.stdout.strip().splitlines()[-3:])


cc("sim.exe", []); cc("sim_old.exe", ["-DGS_HOLD_X10=650u", "-DGS_FULL_X10=0u"])  # first version of the scheduler
jobs = [l for l in (R / "docs/thesis/jobs.txt").read_text().splitlines() if l.strip()]
with cf.ThreadPoolExecutor(max(1, min(5, (os.cpu_count() or 2) - 1))) as ex:
    res = list(ex.map(job, jobs))
(O / "results.txt").write_text("\n".join(res) + "\n"); print(len(res), "runs")
