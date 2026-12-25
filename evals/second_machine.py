"""Compare a full run on this machine with the committed results.

    python verify.py                    (the full run, about a quarter of an hour; it rewrites results/)
    python -m evals.second_machine      writes results/second_machine.json and puts the committed results back

Image libraries do not round the same way on every system, so a file on the edge of a threshold can fall on the
other side. This records how many numbers moved, and which.
"""

import json
import platform
import subprocess

from .common import RESULTS, ROOT, load, save

FILES = ["survival", "survival_video", "lookalikes", "planted_labels", "tamper", "network"]


def git(*args):
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return done.stdout if done.returncode == 0 else None


def differences(old, new, where=""):
    """Every value that is not the same, as (place, committed, here). Lists of the same length go item by item."""
    if isinstance(old, dict) and isinstance(new, dict):
        keys = sorted(set(old) | set(new))
        return [d for key in keys for d in differences(old.get(key), new.get(key), f"{where}.{key}")]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [d for i, (a, b) in enumerate(zip(old, new)) for d in differences(a, b, f"{where}[{i}]")]
    return [] if old == new else [(where.lstrip("."), old, new)]


def why_not_found(creative, step):
    """For a file whose record is found on one system only: where its own record stands in the shortlist here."""
    import numpy as np

    from adlabel import core, stress
    from adlabel.fingerprint import LOOK, VOTERS, Index, features

    from .survival import WORK, store_for

    store = store_for("images")
    files = {name: data for name, _, data in stress.run((WORK / "images" / f"{creative}.signed").read_bytes())}
    own = core.check(files["untouched"], store)["match"]["id"]
    picture = core._pictures(files[step], core.check(files[step], store)["mime"])[0][1]
    index = store.index()
    mine = [record for record, _ in index.items].index(own)
    xy, desc = features(picture, limit=LOOK)
    sims = desc[::VOTERS] @ index.desc.T                 # the vote of Index.match, repeated here to read the ranking
    near = np.argpartition(sims, -3, axis=1)[:, -3:]
    close = np.sqrt(np.maximum(0, 2 - 2 * np.take_along_axis(sims, near, 1)))
    rows, best = np.arange(len(near)), close.argmin(1)
    votes = np.zeros(len(index.items))
    np.add.at(votes, index.owner[near[rows, best]], 1 - close[rows, best] / (close.max(1) + 1e-6))
    grey = core.cv2.cvtColor(picture, core.cv2.COLOR_BGR2GRAY)
    direct = Index._verify(grey, xy, desc @ index.desc[index.owner == mine].T, index.items[mine][1])
    return {"creative": creative, "step": step, "place_of_own_record": int((votes > votes[mine]).sum()) + 1,
            "records_checked": Index.match.__defaults__[0], "matches_when_checked_directly": bool(direct)}


def main():
    files = {}
    for name in FILES:
        committed = git("show", f"HEAD:results/{name}.json")
        if committed is None:
            raise SystemExit(f"results/{name}.json is not in the last commit")
        diff = differences(json.loads(committed), load(name))
        rows = [d for d in diff if d[0].startswith("rows[")]
        if name == "survival":
            fresh = load(name)["rows"]
            moved = sorted({int(d[0][5:d[0].index("]")]) for d in rows if d[0].endswith("[4]")})
            traced = [why_not_found(*fresh[i][:2]) for i in moved]
        files[name] = {"identical": not diff, "numbers_that_differ": [list(d) for d in diff if d not in rows],
                       "rows_that_differ": len(rows)}
    s = load("survival")["images"]
    worst = min(s["steps"], key=lambda k: s["steps"][k]["fingerprint_percent"])
    w = s["steps"][worst]
    here = {"record_found_after_any_export_percent": s["after_any_export"]["fingerprint_percent"],
            "weakest_step": worst, "weakest_step_found": w["fingerprint"],
            "weakest_step_percent": w["fingerprint_percent"], "files_per_step": w["files"]}
    for name in FILES:                       # put the committed results back, so the documents still match them
        (RESULTS / f"{name}.json").write_text(git("show", f"HEAD:results/{name}.json"), encoding="utf-8", newline="\n")
    save("second_machine", {
        "system": platform.system(), "python": platform.python_version(),
        "commit": (git("rev-parse", "HEAD") or "").strip(),
        "identical_files": sorted(n for n, f in files.items() if f["identical"]),
        "different_files": {n: f for n, f in files.items() if not f["identical"]}, "here": here,
        # The other result files are identical, so only the survival threshold of check 2a can have moved.
        "thresholds_still_met": w["fingerprint_percent"] >= 95 and set(files) - {"survival"} <= {
            n for n, f in files.items() if f["identical"]},
        "records_found_on_one_system_only": traced})
    same = sum(f["identical"] for f in files.values())
    print(f"{same} of {len(FILES)} result files identical to the committed ones on {platform.system()}.")


if __name__ == "__main__":
    main()
