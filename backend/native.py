"""Build the local AlertSafe adapter without Cargo or global installs."""

import ctypes as C
import os
import subprocess
import sys
from shutil import which

import numpy as np

from backend.paths import ROOT

BUILD = ROOT / "build"
LIB = BUILD / (
    "alert_day.dll"
    if sys.platform == "win32"
    else "libalert_day.dylib"
    if sys.platform == "darwin"
    else "libalert_day.so"
)


def build():
    rustc = os.environ.get("RUSTC", "rustc")
    if not which(rustc):
        raise SystemExit(
            "Rust compiler not found. Install Rust 1.90+ or set RUSTC to the rustc executable, then retry."
        )
    BUILD.mkdir(exist_ok=True)
    base = ROOT / "vendor" / "alertsafe" / "crates"
    opts = [rustc, "--edition=2021", "-O", "--out-dir", str(BUILD)]
    if sys.platform == "win32" and "windows-gnu" in subprocess.check_output(
        [opts[0], "-vV"], text=True
    ):
        opts.extend(["-C", "link-self-contained=yes"])
    deps = ["-L", str(BUILD)]
    for crate in ("alertsafe-rules", "alertsafe-codec"):
        name = crate.replace("-", "_")
        subprocess.run(
            [
                *opts,
                "--crate-type",
                "rlib",
                "--crate-name",
                name,
                str(base / crate / "src/lib.rs"),
                *deps,
            ],
            check=True,
        )
        deps.extend(["--extern", f"{name}={BUILD / ('lib'+name+'.rlib')}"])
    subprocess.run(
        [
            *opts,
            "--crate-type",
            "cdylib",
            "--crate-name",
            "alert_day",
            str(ROOT / "native" / "bridge.rs"),
            *deps,
        ],
        check=True,
    )
    print(LIB)


class AlertSafe:
    def __init__(self):
        if not LIB.exists():
            raise FileNotFoundError(
                "Build the native codec first: uv run --locked python -m backend.native"
            )
        lib = self.lib = C.CDLL(str(LIB))
        p, size, f, i = C.c_void_p, C.c_size_t, C.c_double, C.c_int64
        lib.compress_day.argtypes = [p, size, i, p, size, f, f, p, size, p]
        lib.compress_day.restype = size
        lib.decode_day.argtypes = [p, size, p, size]
        lib.decode_day.restype = C.c_bool

    def encode(self, x, step, rules, cap, slack):
        vals = np.ascontiguousarray(x, np.float64)
        out = C.create_string_buffer(64 * len(vals) + 2048)
        rec = np.empty_like(vals)
        spec = np.ascontiguousarray(
            [(r.width, (">", ">=", "<", "<=").index(r.op), r.limit) for r in rules], dtype=np.int64
        )
        n = self.lib.compress_day(
            vals.ctypes.data,
            len(vals),
            60000 * step,
            spec.ctypes.data,
            len(rules),
            cap,
            slack,
            out,
            len(out),
            rec.ctypes.data,
        )
        if not n or not np.isfinite(rec).all():
            raise ValueError("Invalid encoder result")
        return out.raw[:n], rec

    def decode(self, data, count):
        result = np.empty(count, np.float64)
        if not self.lib.decode_day(data, len(data), result.ctypes.data, count):
            raise ValueError("Bad AlertSafe record")
        return result


if __name__ == "__main__":
    build()
