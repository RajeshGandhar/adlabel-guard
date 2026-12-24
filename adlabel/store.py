"""Signed records on this machine.

records/<id>.json       how the creative was made, signed
records/<id>.npz        its fingerprint; the record holds the hash of this file
records/<id>.receipt    hash of the exact file that was issued, signed

The receipt exists because C2PA leaves padding bytes inside the manifest unprotected:
changing one of them still validates. The receipt covers every byte.
"""

import base64
import hashlib
import io
import json
import re
from pathlib import Path

import numpy as np
from cryptography.exceptions import InvalidSignature

from .fingerprint import Index
from .provenance import Keys

ID = re.compile(r"[0-9a-f]{32}")


class Tampered(Exception):
    """A record, fingerprint or receipt does not match its signature."""


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class Store:
    def __init__(self, folder=".adlabel"):
        self.folder = Path(folder)
        self.records = self.folder / "records"
        self.records.mkdir(parents=True, exist_ok=True)
        self.keys = Keys(self.folder / "keys")
        self._index, self._seen = None, None
        self.damaged = []

    def _path(self, record_id, suffix):
        if not ID.fullmatch(record_id or ""):
            raise Tampered("The record id is malformed.")
        return self.records / (record_id + suffix)

    def _signed(self, path, body):
        signature = base64.b64encode(self.keys.sign(canonical(body))).decode()
        path.write_text(json.dumps({"body": body, "signature": signature}, ensure_ascii=False, indent=1),
                        encoding="utf-8")

    def _open(self, path):
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            body = envelope["body"]
            self.keys.verify(base64.b64decode(envelope["signature"], validate=True), canonical(body))
            return body
        except FileNotFoundError:
            raise
        except (InvalidSignature, ValueError, KeyError, TypeError) as error:
            raise Tampered(f"{path.name} was changed after it was signed.") from error

    def add(self, record, prints):
        """Save the record. `prints` is a list of fingerprints, one per key frame."""
        buffer = io.BytesIO()
        np.savez_compressed(buffer, count=len(prints),
                            **{f"{i}_{k}": v for i, fp in enumerate(prints) for k, v in fp.items()})
        data = buffer.getvalue()
        record = dict(record, fingerprint_sha256=sha256(data))
        self._path(record["id"], ".npz").write_bytes(data)
        self._signed(self._path(record["id"], ".json"), record)
        return record, sha256(canonical(record))

    def issue(self, record_id, data):
        self._signed(self._path(record_id, ".receipt"), {"record_id": record_id, "file_sha256": sha256(data)})

    def get(self, record_id):
        """Return (record, hash). Raises Tampered, or FileNotFoundError if unknown."""
        record = self._open(self._path(record_id, ".json"))
        if record.get("id") != record_id:
            raise Tampered("The record was moved to another id.")
        return record, sha256(canonical(record))

    def receipt(self, record_id):
        body = self._open(self._path(record_id, ".receipt"))
        if body.get("record_id") != record_id:
            raise Tampered("The receipt belongs to another record.")
        return body["file_sha256"]

    def prints(self, record_id):
        record, _ = self.get(record_id)
        data = self._path(record_id, ".npz").read_bytes()
        if sha256(data) != record["fingerprint_sha256"]:
            raise Tampered("The fingerprint was changed after it was signed.")
        with np.load(io.BytesIO(data), allow_pickle=False) as z:
            return [{k: z[f"{i}_{k}"] for k in ("xy", "desc", "thumb", "frame", "plate")}
                    for i in range(int(z["count"]))]

    def index(self):
        """Fingerprints of every intact record. Damaged ones are listed in `damaged`."""
        files = sorted(self.records.glob("*.npz"))
        seen = [(p.name, p.stat().st_mtime_ns) for p in files]
        if self._index is None or seen != self._seen:
            items, self.damaged = [], []
            for path in files:
                try:
                    items += [(path.stem, fp) for fp in self.prints(path.stem)]
                except (Tampered, FileNotFoundError):
                    self.damaged.append(path.stem)
            self._index, self._seen = Index(items), seen
        return self._index
