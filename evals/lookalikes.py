"""Check 2 (second half). Show 2,000 other images to the 200 records and count wrong matches.

Half copy the brand, layout and button of a registered ad. All carry the same AI label.
Run after evals.survival, which creates the records.
"""

from adlabel import label

from . import creatives
from .common import pool_map, rate, save, timed, wilson
from .survival import store_for

COUNT = 2000


def one(index):
    image, kind = creatives.other(index)
    hit = store_for("images").index().match(label.draw(image, label.plan(image)))
    return kind, hit["score"] if hit else None, list(image.shape[1::-1])


def main():
    records = len(store_for("images").index().items)
    rows, summary = pool_map(one, range(COUNT), 20), {}
    for kind in ("lookalike", "unrelated", "all"):
        mine = [score for k, score, _ in rows if kind in (k, "all")]
        wrong = sum(score is not None for score in mine)
        summary[kind] = {"images": len(mine), "wrong_matches": wrong, "percent": rate(wrong, len(mine)),
                         "interval": wilson(wrong, len(mine))}
    wrong = [{"image": i, "kind": kind, "size": size, "score": score}
             for i, (kind, score, size) in enumerate(rows) if score is not None]
    save("lookalikes", {"records": records, **summary, "wrong_matches": wrong})
    print(records, summary)


if __name__ == "__main__":
    timed(main)
