"""Run every acceptance check in SPEC.md from a clean state.

    python verify.py          all checks (half an hour on a busy laptop)
    python verify.py --fast   unit tests, rules, tampering and network only; used by CI

Prints each check with its measured number. Exits 0 only if everything passes.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
VENV = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
OFFICIAL = ("https://egazette.gov.in/", "https://www.meity.gov.in/", "https://www.ascionline.in/")


def use_project_python():
    """Work even when called with a Python that lacks the dependencies."""
    try:
        import c2pa  # noqa: F401
        import psutil  # noqa: F401
        import pytest  # noqa: F401
    except ImportError:
        if not VENV.exists():
            subprocess.run([sys.executable, "-m", "venv", str(ROOT / ".venv")], check=True)
        if Path(sys.executable).resolve() == VENV.resolve():
            sys.exit("Install the project first: python -m pip install -e .[dev]")
        subprocess.run([str(VENV), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-e", ".[dev]"],
                       cwd=ROOT, check=True)
        sys.exit(subprocess.run([str(VENV), *sys.argv], cwd=ROOT).returncode)


def start(name, *args):
    log = open(ROOT / "work" / f"{name}.log", "w", encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return name, time.time(), subprocess.Popen([sys.executable, *args], cwd=ROOT, stdout=log, stderr=log, env=env)


def finish(jobs):
    """Wait for scripts that run side by side. Returns the names that failed."""
    failed = []
    for name, began, process in jobs:
        code = process.wait()
        print(f"  {'done' if code == 0 else 'FAILED'}: {name} ({time.time() - began:.0f}s)", flush=True)
        if code:
            failed.append(name)
            print("\n".join((ROOT / "work" / f"{name}.log").read_text(encoding="utf-8").splitlines()[-15:]))
    return failed


def rules_check():
    from adlabel import rules

    data = rules.load()
    gazette = " ".join(rules.GAZETTE_TEXT.read_text(encoding="utf-8").split())
    good = 0
    for rule in data["rule"]:
        source = data["sources"][rule["source"]]
        dated = hasattr(source.get("date"), "isoformat") and source["url"].startswith(OFFICIAL)
        quoted = bool(rule["quote"]) and (rule["source"] != "it_rules_2026" or rule["quote"] in gazette)
        good += bool(dated and quoted)
    return good, len(data["rule"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fast", action="store_true")
    fast = parser.parse_args().fast
    began = time.time()
    shutil.rmtree(ROOT / "work", ignore_errors=True)
    (ROOT / "work").mkdir(exist_ok=True)
    stale = ["tamper", "network"] if fast else ["tamper", "network", "survival", "survival_video", "lookalikes",
                                                "planted_labels"]
    for name in stale:
        (ROOT / "results" / f"{name}.json").unlink(missing_ok=True)

    print("Measuring from a clean state", flush=True)
    failed = finish([start("unit_tests", "-m", "pytest", "-q", "-p", "no:cacheprovider"),
                     start("tamper", "-m", "evals.tamper"), start("network", "-m", "evals.canary")])
    if not fast:
        failed += finish([start("planted_labels", "-m", "evals.planted"), start("survival", "-m", "evals.survival")])
        # lookalikes needs the 200 records that survival has just made
        failed += finish([start("survival_video", "-m", "evals.survival", "--video"),
                          start("lookalikes", "-m", "evals.lookalikes")])

    from evals.common import load

    def read(name):
        try:
            return load(name)
        except (OSError, ValueError):
            return None

    checks = []

    def add(number, title, measured, passed):
        checks.append((number, title, measured, passed))

    if not fast:
        from adlabel.stress import IMAGE_STEPS

        s, look, plant = read("survival"), read("lookalikes"), read("planted_labels")
        if s:
            steps, after = s["images"]["steps"], s["images"]["after_any_export"]
            complete = set(steps) == set(IMAGE_STEPS) and len(s["rows"]) == 200 * len(IMAGE_STEPS) and all(
                t["files"] == 200 and {"label_percent", "metadata_percent", "fingerprint_percent"} <= set(t)
                for t in steps.values())
            add("1", "Survival published for 200 creatives and every step",
                f"{len(s['rows'])} files over {len(steps)} steps; after an export: label {after['label_percent']}%, "
                f"metadata {after['metadata_percent']}%, fingerprint {after['fingerprint_percent']}%", complete)
            worst = min(steps, key=lambda k: steps[k]["fingerprint_percent"])
            add("2a", "Fingerprint found after a single step, at least 95% in every step",
                f"lowest {steps[worst]['fingerprint_percent']}% ({worst})", steps[worst]["fingerprint_percent"] >= 95)
        else:
            add("1", "Survival published for 200 creatives and every step", "no result", False)
            add("2a", "Fingerprint found after a single step", "no result", False)
        add("2b", "Wrong matches against 2,000 other images, at most 1%",
            f"{look['all']['wrong_matches']} of {look['all']['images']} = {look['all']['percent']}% "
            f"(lookalikes alone {look['lookalike']['percent']}%)" if look else "no result",
            bool(look) and look["all"]["images"] == 2000 and look["all"]["percent"] <= 1
            and look["lookalike"]["percent"] <= 1)
        p = plant and plant["summary"]
        add("3a", "Unreadable labels caught, at least 95% of 200 planted",
            f"{p['caught']} of {p['planted']} = {p['caught_percent']}%" if p else "no result",
            bool(p) and p["planted"] == 200 and p["caught_percent"] >= 95)
        add("3b", "False alarms on readable labels, at most 5%",
            f"{p['false_alarms']} of {p['clean']} = {p['false_alarm_percent']}%" if p else "no result",
            bool(p) and p["clean"] == 200 and p["false_alarm_percent"] <= 5)
    t = read("tamper")
    t = t and t["summary"]
    add("4", "Tampered records and edited metadata always refused",
        f"{t['refused']} of {t['attempts']} refused; {t['untouched_files_accepted']} of {t['untouched_files']} "
        "untouched files accepted" if t else "no result",
        bool(t) and t["attempts"] == 100 == t["refused"] and t["untouched_files_accepted"] == t["untouched_files"])
    good, total = rules_check()
    add("5", "Every rule has an official source link and date", f"{good} of {total} rules", good == total)
    n = read("network")
    n = n and n["summary"]
    add("6", "Nothing is uploaded (network canary)",
        f"{n['leaks']} outside connections; both planted leaks seen: {all(n['controls'].values())}" if n
        else "no result", bool(n) and n["passed"])
    add("-", "Unit tests", "passed" if "unit_tests" not in failed else "failed", "unit_tests" not in failed)

    print("\n" + ("Fast subset, not the full acceptance run" if fast else "Acceptance checks from SPEC.md"))
    for number, title, measured, passed in checks:
        print(f"  {'PASS' if passed else 'FAIL'}  {number:3s} {title}\n            {measured}")
    ok = all(c[3] for c in checks) and not failed
    print(f"\n{'ALL PASS' if ok else 'NOT ALL PASS'} in {(time.time() - began) / 60:.1f} minutes")
    return 0 if ok else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    use_project_python()
    raise SystemExit(main())
