"""Check 4. Tamper with files and records 100 times. Every attempt has to be refused."""

import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np

from adlabel import core, media, provenance
from adlabel.store import Store, sha256

from . import creatives
from .common import DETAILS, rate, save, timed, wilson

MIMES = ["image/png", "image/jpeg", "image/webp"]
EACH = 10


def manifest_span(data, mime):
    """Byte range of the C2PA data inside the file."""
    if mime == "image/png":
        at = data.index(b"caBX")
        return at + 4, at + 4 + int.from_bytes(data[at - 4:at], "big")
    if mime == "image/webp":
        at = data.index(b"C2PA")
        return at + 8, at + 8 + int.from_bytes(data[at + 4:at + 8], "little")
    first = data.index(b"\xff\xeb")
    end = first
    while data[end:end + 2] == b"\xff\xeb":
        end += 2 + int.from_bytes(data[end + 2:end + 4], "big")
    return first + 4, end


class Bench:
    """Two signed files by the honest user and a second set of keys for the attacker."""

    def __init__(self, folder, index):
        self.mime, self.rng = MIMES[index % 3], np.random.default_rng([41, index])
        self.store, self.attacker = Store(folder / "honest"), Store(folder / "attacker")
        self.files = []
        for k in range(2):
            image = creatives.make(5000 + 2 * index + k, 6000 + 2 * index + k, (300, 250))
            self.files.append(core.sign(media.encode(image, self.mime), DETAILS, self.store))
        (self.data, self.record), (self.data2, self.record2) = self.files
        self.path = self.store.records / self.record["id"]

    def flip(self, start, end):
        out = bytearray(self.data)
        out[int(self.rng.integers(start, end))] ^= int(self.rng.integers(1, 256))
        return bytes(out)

    def envelope(self, change, keys=None, suffix=".json"):
        path = self.path.with_suffix(suffix)
        body = json.loads(path.read_text(encoding="utf-8"))
        change(body["body"])
        path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
        if keys:
            self.store._signed.__func__(type("S", (), {"keys": keys})(), path, body["body"])


def picture_byte(b):
    start, end = manifest_span(b.data, b.mime)
    n = len(b.data)
    return b.flip(end + 8, n - 16) if n - end > start else b.flip(start // 2, start - 40)


def manifest_byte(b):
    return b.flip(*manifest_span(b.data, b.mime))


def manifest_record_id(b):
    """Point the metadata at another valid record."""
    return b.data.replace(b.record["id"].encode(), b.record2["id"].encode())


def moved_manifest(b):
    """Move the whole manifest onto another picture."""
    (s, e), (s2, e2) = manifest_span(b.data, b.mime), manifest_span(b.data2, b.mime)
    return b.data[:s] + b.data2[s2:e2] + b.data[e:]


def attacker_signs(b):
    """Sign the same claims with a certificate that has the same names."""
    _, digest = b.store.get(b.record["id"])
    plain = media.encode(media.decode(b.data), b.mime)
    return provenance.embed(plain, b.mime, b.attacker.keys, b.record["id"], digest, "created", b.record["title"])


def record_field(b):
    field = ["approved_by", "tool", "title", "signed_at", "consent"][int(b.rng.integers(5))]
    b.envelope(lambda body: body.update({field: "changed"}))
    return b.data


def record_swapped(b):
    """Put another correctly signed record in its place."""
    shutil.copy(b.store.records / (b.record2["id"] + ".json"), b.path.with_suffix(".json"))
    return b.data


def record_resigned(b):
    """Change the record and sign it with the attacker's key."""
    b.envelope(lambda body: body.update(ai_parts=["nothing"]), b.attacker.keys)
    return b.data


def fingerprint_swapped(b):
    shutil.copy(b.store.records / (b.record2["id"] + ".npz"), b.path.with_suffix(".npz"))
    return b.data


def receipt_edited(b):
    """Edit the file and write its new hash into the receipt."""
    data = manifest_byte(b)
    b.envelope(lambda body: body.update(file_sha256=sha256(data)), suffix=".receipt")
    return data


ATTACKS = [picture_byte, manifest_byte, manifest_record_id, moved_manifest, attacker_signs, record_field,
           record_swapped, record_resigned, fingerprint_swapped, receipt_edited]


def main():
    rows, honest = [], 0
    for index in range(EACH):
        for attack in ATTACKS:
            with tempfile.TemporaryDirectory() as folder:
                b = Bench(Path(folder), index)
                honest += core.check_metadata(b.data, b.mime, b.store)["status"] == "valid"
                before = [sha256(p.read_bytes()) for p in sorted(b.store.records.iterdir())]
                data = attack(b)
                after = [sha256(p.read_bytes()) for p in sorted(b.store.records.iterdir())]
                assert data != b.data or before != after, "the attack changed nothing"
                alone = provenance.read(data, b.mime, b.store.keys)["state"]
                status = core.check_metadata(data, b.mime, b.store)["status"]
                rows.append({"attack": attack.__name__, "type": b.mime, "refused": status != "valid",
                             "status": status, "c2pa_alone": alone})
    refused = sum(r["refused"] for r in rows)
    slipped = Counter(r["attack"] for r in rows if r["c2pa_alone"] == "trusted")
    summary = {"attempts": len(rows), "refused": refused, "percent": rate(refused, len(rows)),
               "interval": wilson(refused, len(rows)), "untouched_files_accepted": honest, "untouched_files": len(rows),
               "c2pa_alone_still_trusted": dict(slipped)}
    save("tamper", {"summary": summary, "rows": rows})
    print(summary)


if __name__ == "__main__":
    timed(main)
