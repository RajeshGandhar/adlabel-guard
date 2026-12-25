"""Draw the chart and write the measured numbers into README.md and REPORT.md.

Text between <!-- name --> and <!-- /name --> is generated here from results/, so no
number is typed by hand. `--check` fails if the documents are out of date.
"""

import re
import sys

from .common import RESULTS, ROOT, load

INK, SOFT, GRID, BAR = "#191919", "#666666", "#e4e4e4", "#257de0"
PANELS = [("label", "Label still readable"), ("metadata", "Metadata still valid"),
          ("fingerprint", "Record found by fingerprint")]
DOCS = ["README.md", "REPORT.md"]


def chart(images):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    plt.rcParams["font.family"] = "DejaVu Sans"
    names = list(images["steps"])
    fig, axes = plt.subplots(1, 3, figsize=(11, 6.4), sharey=True, dpi=150)
    fig.patch.set_facecolor("white")
    for ax, (key, title) in zip(axes, PANELS):
        values = [images["steps"][n][key + "_percent"] for n in names]
        rows = range(len(names))
        ax.barh(rows, values, height=0.62, color=BAR, zorder=2)
        for y, v in zip(rows, values):
            ax.text(v + 2, y, f"{v:.0f}" if v in (0, 100) else f"{v:.1f}", va="center", fontsize=8.5, color=INK)
        ax.set_title(title, fontsize=11, color=INK, loc="left", pad=10)
        ax.set_xlim(0, 118)
        ax.set_xticks([0, 50, 100], ["0%", "50%", "100%"])
        ax.xaxis.grid(True, color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, colors=SOFT, labelsize=8.5)
        for side in ax.spines.values():
            side.set_visible(False)
    axes[0].set_yticks(range(len(names)), [images["steps"][n]["about"] for n in names], color=INK, fontsize=9)
    axes[0].invert_yaxis()
    fig.text(0.008, 0.965, "What survives each export step", fontsize=14, color=INK, weight="bold")
    fig.text(0.008, 0.012, f"{images['creatives']} generated creatives per step. Share of files, in percent.",
             fontsize=8.5, color=SOFT)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(RESULTS / "survival.png", metadata={"Software": None})
    plt.close(fig)


def survival_table(data):
    rows = ["| Step | Label readable | Metadata valid | Record found |", "|---|---:|---:|---:|"]
    for step in data["steps"].values():
        rows.append(f"| {step['about']} | {step['label_percent']:g}% | {step['metadata_percent']:g}% "
                    f"| {step['fingerprint_percent']:g}% |")
    return "\n".join(rows)


def blocks():
    s, video = load("survival")["images"], load("survival_video")
    look, p, t = load("lookalikes"), load("planted_labels")["summary"], load("tamper")["summary"]
    n = load("network")["summary"]
    after, area = s["after_any_export"], s["label_area_percent"]
    worst = min(s["steps"], key=lambda k: s["steps"][k]["fingerprint_percent"])
    w = s["steps"][worst]
    lost = "\n".join(f"| {step['about']} | " + "; ".join(
        f"{why}: {count}" for why, count in sorted(step["label_lost_because"].items(), key=lambda x: -x[1])) + " |"
        for step in s["steps"].values() if step["label_lost_because"])
    return {
        "headline": f"**After an export step, {after['fingerprint_percent']:g}% of files could still be matched to "
                    f"their signed record.** Valid metadata was left in {after['metadata_percent']:g}% and a readable "
                    f"label in {after['label_percent']:g}%. "
                    f"({after['files']:,} exported files: {s['creatives']} creatives, {len(s['steps']) - 1} steps.)",
        "checks": "\n".join([
            "| Check | Target | Measured |", "|---|---|---|",
            f"| Record found after one step | at least 95% | lowest step {w['fingerprint_percent']:g}% "
            f"({w['about'].lower()}) |",
            f"| Wrong matches, {look['all']['images']:,} other images | at most 1% | {look['all']['percent']:g}% "
            f"({look['all']['wrong_matches']}); lookalikes only {look['lookalike']['percent']:g}% |",
            f"| Unreadable labels caught | at least 95% | {p['caught_percent']:g}% of {p['planted']} |",
            f"| False alarms on readable labels | at most 5% | {p['false_alarm_percent']:g}% of {p['clean']} |",
            f"| Tampering refused | all | {t['refused']} of {t['attempts']} |",
            f"| Files sent off the computer | none | {n['leaks']} connections |"]),
        "survival": survival_table(s),
        "survival_video": survival_table(video),
        "label_lost": "| Step | Why the label failed (files) |\n|---|---|\n" + lost,
        "area": f"The label covers {area['median']:g}% of the creative in the median case and {area['largest']:g}% "
                "in the worst one, a small banner.",
        "intervals": f"95% intervals: record found after the weakest step {w['fingerprint_interval'][0]:g} to "
                     f"{w['fingerprint_interval'][1]:g}%, unreadable labels caught {p['caught_interval'][0]:g} to "
                     f"{p['caught_interval'][1]:g}%, false alarms {p['false_alarm_interval'][0]:g} to "
                     f"{p['false_alarm_interval'][1]:g}%, wrong matches {look['all']['interval'][0]:g} to "
                     f"{look['all']['interval'][1]:g}%, tampering refused "
                     f"{t['interval'][0]:g} to {t['interval'][1]:g}%.",
        "second_machine": second_machine(),
        "c2pa_alone": f"C2PA validation on its own still answered \"trusted\" for "
                      f"{t['c2pa_alone_still_trusted'].get('manifest_byte', 0)} of 10 random byte changes inside the "
                      "manifest area.",
    }


def second_machine():
    """One paragraph on the full run that was repeated on another system, from results/second_machine.json."""
    try:
        m = load("second_machine")
    except OSError:
        return "The full run has not been repeated on a second machine."
    total = len(m["identical_files"]) + len(m["different_files"])
    text = (f"A reviewing session repeated the full run on {m['system']} with Python {m['python'].rsplit('.', 1)[0]}. "
            f"{'Every acceptance threshold was met' if m['thresholds_still_met'] else 'Not every threshold was met'}, "
            f"and {len(m['identical_files'])} of {total} result files were identical to the ones published here.")
    if m["different_files"]:
        h, one = m["here"], m["records_found_on_one_system_only"]
        text += (f" The survival run differed: the weakest step found {h['weakest_step_found']} of "
                 f"{h['files_per_step']} records ({h['weakest_step_percent']:g}%), and "
                 f"{h['record_found_after_any_export_percent']:g}% after any export step.")
        if len(one) == 1 and one[0]["matches_when_checked_directly"]:
            text += (f" One file made the difference: its own record was number {one[0]['place_of_own_record']} on "
                     f"the shortlist, and only the first {one[0]['records_checked']} are checked. Checked directly, "
                     "it matches. Arithmetic differs a little from one system to the next, and that decides such a "
                     "close call.")
        text += " The numbers on this page are from Windows."
    return text


def fill(text, values):
    for name in re.findall(r"<!-- (\w+) -->", text):
        text = re.sub(rf"<!-- {name} -->.*?<!-- /{name} -->",
                      lambda _, n=name: f"<!-- {n} -->\n{values[n]}\n<!-- /{n} -->", text, flags=re.S)
    return text


def main(check=False):
    values, stale = blocks(), []
    for name in DOCS:
        path = ROOT / name
        old = path.read_text(encoding="utf-8")
        new = fill(old, values)
        if new != old:
            stale.append(name)
            if not check:
                path.write_text(new, encoding="utf-8", newline="\n")
    if check:
        print("Out of date: " + ", ".join(stale) if stale else "Documents match the results.")
        return 1 if stale else 0
    chart(load("survival")["images"])
    print("Updated: " + (", ".join(stale) or "nothing"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--check" in sys.argv))
