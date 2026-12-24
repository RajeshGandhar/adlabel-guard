"""The one-page record: a self-contained HTML page that prints on A4."""

import base64
import html

import cv2

from . import media, rules

MARK = {"pass": "Pass", "fail": "Fail", "person": "A person must decide", "n/a": "Does not apply"}
STYLE = """
@page{size:A4;margin:11mm}*{box-sizing:border-box}
body{font:13px/1.45 system-ui,"Nirmala UI","Noto Sans Devanagari",sans-serif;color:#1b1f1d;margin:0 auto;max-width:190mm;padding:16px}
h1{font-size:21px;margin:0}h2{font-size:13px;margin:14px 0 4px}p{margin:4px 0}
.top{display:flex;gap:18px;margin-top:12px}.top img{max-width:62mm;max-height:58mm;border:1px solid #c9cfcb}
dl{display:grid;grid-template-columns:32mm 1fr;gap:2px 10px;margin:0}dt{color:#56605a}dd{margin:0;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%;font-size:11px}td,th{border-top:1px solid #d8ddda;padding:3px 6px 3px 0;text-align:left;vertical-align:top}
.pass{color:#1c6b3f}.fail{color:#a82a1e;font-weight:600}.person{color:#7d4a00;font-weight:600}
@media print{body{padding:0;font-size:12px}table{font-size:10.5px}td,th{padding:2px 6px 2px 0}}
.note{border-top:1px solid #1b1f1d;margin-top:12px;padding-top:6px;color:#56605a;font-size:11px}
"""


def thumbnail(data, longest=520):
    mime = media.kind(data)
    image = media.frames(data, 3)[1][1] if mime == "video/mp4" else media.decode(data)
    f = longest / max(image.shape[:2])
    if f < 1:
        image = cv2.resize(image, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    return "data:image/jpeg;base64," + base64.b64encode(media.encode(image, "image/jpeg", 85)).decode()


def _detail(rule):
    """The Result column already says that a person must decide, so say why instead."""
    return rule["why"] if rule["detail"] == rules.LEFT_TO_A_PERSON else rule["detail"]


def page(data, result):
    e = html.escape
    record = result["record"] or {}
    facts = [("Verdict", result["verdict_text"]), ("Title", record.get("title", "No record")),
             ("AI parts", ", ".join(record.get("ai_parts", [])) or "Not stated"), ("Tool", record.get("tool", "")),
             ("Approved by", record.get("approved_by", "")), ("Consent", record.get("consent", "") or "Not stated"),
             ("Signed", record.get("signed_at", "")), ("Checked", result["checked_at"]),
             ("Record", record.get("id", "")), ("Replaces", record.get("replaces") or "Nothing"),
             ("File SHA-256", result["sha256"]),
             ("Label", result["label"]["summary"]), ("Metadata", result["metadata"]["summary"]),
             ("Match", result["match"]["summary"])]
    rows = "".join(
        f"<tr><td>{e(r['requirement'])}<br><a href=\"{e(r['url'])}\">{e(r['clause'])}</a>, {r['date']}"
        f"{' (draft)' if r['source_status'] == 'draft' else ''}</td>"
        f"<td class='{r['status']}'>{MARK[r['status']]}</td><td>{e(_detail(r))}</td></tr>"
        for r in result["rules"] if r["status"] != "n/a")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>AdLabel record</title><style>{STYLE}</style>
<h1>AI label record</h1><div class="top"><img src="{thumbnail(data)}" alt="The creative"><dl>
{''.join(f'<dt>{e(k)}</dt><dd>{e(str(v))}</dd>' for k, v in facts if v)}</dl></div>
<h2>Requirements</h2><table><tr><th>Requirement and source</th><th>Result</th><th>Detail</th></tr>{rows}</table>
<p class="note">Made on this computer by AdLabel Guard. This is an engineering check, not legal advice, and it does not
say that the ad complies with the law. What the maker declared was not verified. The time comes from this computer's clock.</p></html>"""
