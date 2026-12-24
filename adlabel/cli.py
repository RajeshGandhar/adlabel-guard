"""Command line: sign, check, fix, stress, web."""

import argparse
import json
import sys
from pathlib import Path

from . import core, media, report, rules, stress
from .store import Store, Tampered

SIGN = {"pass": "ok  ", "fail": "FAIL", "person": "you ", "n/a": "-   "}


def _show(result):
    print(result["verdict_text"])
    for key in ("label", "metadata", "match"):
        print(f"  {key:9s} {result[key]['summary']}")
    print("\nRequirements")
    for rule in result["rules"]:
        if rule["status"] != "n/a":
            draft = " [draft rule]" if rule["source_status"] == "draft" else ""
            print(f"  {SIGN[rule['status']]} {rule['requirement']}{draft}\n       {rule['detail']}")
            if rule["status"] == "person":
                print(f"       Why: {rule['why']}")
            print(f"       {rule['clause']}, {rule['date']}, {rule['url']}")
    print("\nThis is an engineering check, not legal advice.")


def _add_details(p, required):
    p.add_argument("--title", required=required)
    p.add_argument("--ai-part", action="append", required=required, help="what is AI, for example 'background'")
    p.add_argument("--tool", required=required, help="the AI tool used")
    p.add_argument("--approved-by", required=required)
    p.add_argument("--kind", choices=["created", "enhanced"], default="created")
    p.add_argument("--use", action="append", choices=[*rules.LISTED_USES, "ai_recommendation"],
                   help="declare a listed use")
    p.add_argument("--consent", help="who agreed to their likeness or voice being used")
    p.add_argument("--notes")


def _details(a):
    return {"title": a.title, "ai_parts": a.ai_part, "tool": a.tool, "approved_by": a.approved_by, "kind": a.kind,
            "uses": a.use, "consent": a.consent, "notes": a.notes}


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"Saved {path}")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="adlabel", description=__doc__)
    parser.add_argument("--store", default=".adlabel", help="folder for records and keys (default: .adlabel)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("sign", help="label a creative, record how it was made, write C2PA metadata")
    p.add_argument("file", type=Path)
    p.add_argument("-o", "--out", type=Path)
    _add_details(p, True)
    p = sub.add_parser("check", help="check label, metadata and record; exit code 1 if something must be fixed")
    p.add_argument("file", type=Path)
    p.add_argument("--json", action="store_true")
    p.add_argument("--report", type=Path, help="also save the one-page record")
    p = sub.add_parser("fix", help="label and sign again, using the matching record or new details")
    p.add_argument("file", type=Path)
    p.add_argument("-o", "--out", type=Path)
    _add_details(p, False)
    p = sub.add_parser("stress", help="run a file through the export steps and check each result")
    p.add_argument("file", type=Path)
    p.add_argument("--keep", type=Path, help="folder to save every version in")
    p = sub.add_parser("web", help="open the local web app")
    p.add_argument("--port", type=int, default=8765)
    a = parser.parse_args(argv)

    try:
        store = Store(a.store)
        if a.command == "web":
            from .web import serve
            return serve(store, a.port)
        data = a.file.read_bytes()
        out = getattr(a, "out", None) or a.file.with_name(a.file.stem + ".labelled" + media.SUFFIX[media.kind(data)])
        if a.command == "sign":
            signed, record = core.sign(data, _details(a), store)
            _write(out, signed)
            print(f"Record {record['id']}")
        elif a.command == "fix":
            signed, record = core.fix(data, store, _details(a) if a.title else None)
            _write(out, signed)
            print(f"Record {record['id']}")
        elif a.command == "check":
            result = core.check(data, store)
            if a.report:
                a.report.write_text(report.page(data, result), encoding="utf-8")
            print(json.dumps(result, ensure_ascii=False, indent=1)) if a.json else _show(result)
            return 1 if result["verdict"] == "fix" else 0
        else:
            print(f"{'step':18s}{'label':11s}{'metadata':11s}record")
            for name, about, copy in stress.run(data):
                r = core.check(copy, store)
                print(f"{name:18s}{'readable' if r['label']['readable'] else 'LOST':11s}{r['metadata']['status']:11s}"
                      f"{'found' if r['match']['found'] else 'LOST':8s}{about}")
                if a.keep:
                    a.keep.mkdir(parents=True, exist_ok=True)
                    (a.keep / (name + media.SUFFIX[media.kind(copy)])).write_bytes(copy)
        return 0
    except (media.Unsupported, ValueError, Tampered, OSError) as error:
        print(f"adlabel: {error}", file=sys.stderr)
        return 2
