"""Shared by the evaluation scripts: a worker pool, result files and fixed inputs."""

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# One thread per worker process; the pool provides the parallelism.
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

ROOT = Path(__file__).parent.parent
RESULTS, WORK = ROOT / "results", ROOT / "work"
# Set ADLABEL_WORKERS to use more of an idle machine.
WORKERS = int(os.environ.get("ADLABEL_WORKERS", max(1, min(4, (os.cpu_count() or 2) - 1))))
DETAILS = {"title": "Test creative", "ai_parts": ["background", "product picture"], "tool": "Generated test image",
           "approved_by": "Test approver", "uses": ["product_not_built"], "kind": "created"}


def _start():
    import cv2
    cv2.setNumThreads(1)
    if os.name == "nt":  # stay out of the way of other programs
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    else:
        os.nice(5)


def pool_map(function, jobs, chunk=1):
    """Run in worker processes and keep the order of the jobs."""
    with ProcessPoolExecutor(WORKERS, initializer=_start) as pool:
        return list(pool.map(function, jobs, chunksize=chunk))


def save(name, data):
    RESULTS.mkdir(exist_ok=True)
    text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    (RESULTS / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")


def load(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def rate(part, whole):
    return round(100 * part / whole, 2) if whole else 0.0


def wilson(part, whole):
    """95% interval for a share, in percent."""
    if not whole:
        return [0.0, 100.0]
    z, p = 1.96, part / whole
    mid, half = p + z * z / (2 * whole), z * (p * (1 - p) / whole + z * z / (4 * whole * whole)) ** 0.5
    scale = 1 + z * z / whole
    return [round(100 * max(0, mid - half) / scale, 2), round(100 * min(1, (mid + half) / scale), 2)]


def timed(function):
    start = time.time()
    function()
    print(f"[{Path(sys.argv[0]).stem}] {time.time() - start:.0f}s", flush=True)
