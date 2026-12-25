"""Compile and link all three firmwares for Cortex-M3 with clang (pip install ziglang).
This proves that the target code compiles, links and fits. It does not replace the
Keil build and its output is not meant for programming.
Usage: python tools/crosscheck/build.py [control] [measure] [hmi]   (default: all)
A name with _proteus (control_proteus ...) is the build for the Proteus simulation: STM32F103R6."""
import concurrent.futures as cf
import pathlib
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "target"
CC = [sys.executable, "-m", "ziglang", "cc", "-target", "thumb-freestanding-eabi", "-mcpu=cortex_m3"]
COMMON = ["common/fsd_proto.c", "common/fsd_params.c", "drivers/fsd/bsp.c", "drivers/fsd/bus_uart.c",
          "tools/crosscheck/startup.c"]


def build(name):
    node, _, sim = name.partition("_")
    opt = ["-DSIM_PROTEUS"] if sim else []
    ld = "f103r6.ld" if sim else "f103vb.ld"
    fmax, rmax = (32768, 10240) if sim else (131072, 20480)
    src = sorted((ROOT / node / "core").glob("*.c")) + [ROOT / node / "target/main.c"] + [ROOT / c for c in COMMON]
    inc = ["common", "drivers/fsd", "drivers/cmsis", f"{node}/core", f"{node}/target", "tools/crosscheck/include"]
    elf = OUT / f"{name}.elf"
    r = subprocess.run([str(x) for x in CC + ["-std=gnu99", "-Os", "-g", "-Wall", "-Wextra", "-Wno-unused-parameter",
                       "-ffunction-sections", "-fdata-sections", "-DSTM32F103xB", "-DBOARD_HW_CONFIRMED=1", *opt,
                       "-Wl,--gc-sections", "-T", ROOT / "tools/crosscheck" / ld] + [f"-I{ROOT / i}" for i in inc]
                       + src + ["-o", elf]], capture_output=True, text=True)
    if r.returncode or not elf.exists():
        return name, r.stderr[-4000:] or "no output"
    b = elf.read_bytes()
    off, size, num = struct.unpack_from("<I", b, 32)[0], *struct.unpack_from("<HH", b, 46)
    flash = ram = 0
    for i in range(num):
        _, typ, flags, addr, _, sz = struct.unpack_from("<6I", b, off + i * size)
        if flags & 2:
            ram += sz if addr >= 0x20000000 else 0
            flash += sz if typ != 8 else 0
    return name, f"OK  flash {flash} B ({flash * 100 / fmax:.0f} %)  static RAM {ram} B ({ram * 100 / rmax:.0f} %)\n{r.stderr[-1500:]}"


OUT.mkdir(parents=True, exist_ok=True)
with cf.ThreadPoolExecutor(3) as ex:
    res = list(ex.map(build, sys.argv[1:] or [n + s for s in ("", "_proteus") for n in ("control", "measure", "hmi")]))
for n, t in res:
    print(f"{n}: {t}")
sys.exit(not all(t.startswith("OK") for _, t in res))
