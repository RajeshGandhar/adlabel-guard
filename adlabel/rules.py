"""Load the rules file and turn measurements into findings.

A finding is "pass", "fail", "person" (a person must decide) or "n/a".
No outcome means "legally compliant".
"""

import tomllib
from functools import lru_cache
from pathlib import Path

RULES_PATH = Path(__file__).parent / "data" / "rules-india.toml"
GAZETTE_TEXT = Path(__file__).parent / "data" / "sources" / "gsr120e-english.txt"

# Uses listed as examples in ASCI clause 2. Declaring one makes the label required.
LISTED_USES = {
    "synthetic_person": "a synthetic influencer or ambassador",
    "replicated_person": "a real person's likeness or voice, replicated",
    "fabricated_event": "a made-up event or setting that affects how the product is understood",
    "product_not_built": "a product that does not exist yet",
    "product_sound": "synthetic sound for a feature of the product",
}


@lru_cache(maxsize=1)
def load():
    with open(RULES_PATH, "rb") as f:
        return tomllib.load(f)


def thresholds():
    return load()["thresholds"]


def _label(result):
    label = result["label"]
    return ("pass" if label["readable"] else "fail"), label["summary"]


def _sized(result, key, good, bad):
    lines = result["label"]["lines"]
    if not lines:
        return "fail", "No label was found to measure."
    return ("pass", good) if all(line[key] for line in lines) else ("fail", bad)


def _metadata(result):
    meta = result["metadata"]
    return ("pass" if meta["status"] == "valid" else "fail"), meta["summary"]


def _unaltered(result):
    if result["metadata"]["status"] == "valid":
        return "pass", "This is byte for byte the file that was issued."
    if not result["match"]["found"]:
        return "person", "No record matches this file, so there is nothing to compare it with."
    return "fail", "The file was changed after it was issued."


def _needed(result):
    record = result["record"]
    if not record:
        return "person", "No record says how this was made."
    listed = [LISTED_USES[u] for u in record["uses"] if u in LISTED_USES]
    if listed:
        return "pass", "A label is required: the maker declared " + "; ".join(listed) + "."
    return "person", "The declared use is not a listed example. Decide whether it materially influences the buyer."


def _wording(result):
    record, label = result["record"], result["label"]
    if not record:
        return "person", "No record says how this was made, so the wording cannot be compared."
    if not label["lines"]:
        return "fail", "No label was found."
    if label["kind"] != record["label"]["kind"]:
        return "fail", "The label says something different from the record."
    return "pass", "The wording matches the maker's declaration, which the tool cannot verify."


def _continuous(result):
    frames = result["label"].get("frames") or []
    bad = [f["time"] for f in frames if not f["readable"]]
    if bad:
        return "fail", f"Not readable at {', '.join(f'{t:.1f}s' for t in bad[:4])}."
    return "pass", f"Readable in all {len(frames)} sampled frames."


def _hold(result):
    status, text = _continuous(result)
    if status == "fail":
        return status, text
    lines = max(1, len(result["label"]["lines"]))
    if result["duration"] >= 4 * lines:
        return "pass", f"On screen for the full {result['duration']:.1f} seconds."
    return "person", f"The video lasts {result['duration']:.1f} seconds, less than 4 seconds a line."


LEFT_TO_A_PERSON = "A person must decide."
CHECKS = {
    "label_readable": _label,
    "label_size": lambda r: _sized(r, "size_ok", "Every line is tall enough.", "The lettering is too small."),
    "label_contrast": lambda r: _sized(r, "contrast_ok", "Contrast is at least 4.5 to 1.",
                                       "Contrast is below 4.5 to 1."),
    "metadata_valid": _metadata,
    "unaltered": _unaltered,
    "label_needed": _needed,
    "wording": _wording,
    "label_continuous": _continuous,
    "label_hold": _hold,
    "person": lambda r: ("person", LEFT_TO_A_PERSON),
}


def _applies(rule, result):
    when = rule.get("applies")
    if when == "is_video":
        return result["type"] == "video"
    if when == "has_audio":
        return bool(result.get("has_audio"))
    if when == "ai_recommendation":
        return bool(result["record"] and "ai_recommendation" in result["record"]["uses"])
    return True


def evaluate(result):
    data, out = load(), []
    for rule in data["rule"]:
        source = data["sources"][rule["source"]]
        status, detail = CHECKS[rule["check"]](result) if _applies(rule, result) else (
            "n/a", "Does not apply to this file.")
        out.append({
            "id": rule["id"], "requirement": rule["requirement"], "status": status, "detail": detail,
            "why": rule["why"], "clause": rule["clause"], "quote": rule["quote"],
            "quote_kind": rule["quote_kind"], "source": source["title"], "url": source["url"],
            "date": source["date"].isoformat(), "source_status": source["status"],
            "in_force": source["in_force"], "binds": source["binds"],
        })
    return out


def verdict(findings):
    """Drafts are reported but never decide the verdict."""
    live = [f for f in findings if f["source_status"] != "draft"]
    if any(f["status"] == "fail" for f in live):
        return "fix", "Not ready: fix the failed checks."
    if any(f["status"] == "person" for f in live):
        return "person", "Machine checks pass. A person must decide the rest."
    return "pass", "Machine checks pass."
