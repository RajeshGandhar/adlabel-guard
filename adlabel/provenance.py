"""Local signing keys and C2PA manifests. Nothing here opens the network."""

import datetime as dt
import io
import json
from pathlib import Path

import c2pa
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from . import __version__

ASSERTION = "org.adlabelguard.record"
SOURCE_TYPE = "http://cv.iptc.org/newscodes/digitalsourcetype/"
SOURCE_TYPES = {"created": "trainedAlgorithmicMedia", "enhanced": "compositeWithTrainedAlgorithmicMedia"}


def _name(common):
    return x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "AdLabel Guard local"),
                      x509.NameAttribute(NameOID.COMMON_NAME, common)])


def _pem(key):
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())


def create_keys(folder):
    """Make a private certificate authority and a signing key for this machine."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    root, leaf = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    now = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)

    def build(subject, public, days, ca):
        usage = dict.fromkeys(["digital_signature", "content_commitment", "key_encipherment", "data_encipherment",
                               "key_agreement", "key_cert_sign", "crl_sign", "encipher_only", "decipher_only"], False)
        usage.update({"key_cert_sign": True, "crl_sign": True} if ca else {"digital_signature": True})
        cert = (x509.CertificateBuilder().subject_name(_name(subject)).issuer_name(_name("Root"))
                .public_key(public).serial_number(x509.random_serial_number())
                .not_valid_before(now).not_valid_after(now + dt.timedelta(days=days))
                .add_extension(x509.BasicConstraints(ca=ca, path_length=None), True)
                .add_extension(x509.KeyUsage(**usage), True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(root.public_key()), False))
        if not ca:
            cert = cert.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.EMAIL_PROTECTION]), False)
        return cert.sign(root, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)

    root_pem = build("Root", root.public_key(), 3650, True)
    leaf_pem = build("Signer", leaf.public_key(), 1825, False)
    (folder / "signing-key.pem").write_bytes(_pem(leaf))
    (folder / "chain.pem").write_bytes(leaf_pem + root_pem)
    (folder / "root.pem").write_bytes(root_pem)
    # The root key is not kept, so nobody can issue a second signer under it.


class Keys:
    def __init__(self, folder):
        folder = Path(folder)
        if not (folder / "signing-key.pem").exists():
            create_keys(folder)
        self.private = serialization.load_pem_private_key((folder / "signing-key.pem").read_bytes(), None)
        self.chain = (folder / "chain.pem").read_text()
        self.root = (folder / "root.pem").read_text()

    def sign(self, data):
        return self.private.sign(data, ec.ECDSA(hashes.SHA256()))

    def sign_raw(self, data):
        """COSE wants r and s as fixed-width numbers, not DER."""
        r, s = decode_dss_signature(self.sign(data))
        return r.to_bytes(32, "big") + s.to_bytes(32, "big")

    def verify(self, signature, data):
        """Raises if the signature is wrong."""
        self.private.public_key().verify(signature, data, ec.ECDSA(hashes.SHA256()))

    def context(self):
        """C2PA settings: trust only this machine's root, and never fetch anything."""
        return c2pa.Context.from_dict({
            "trust": {"user_anchors": self.root, "trust_config": "1.3.6.1.5.5.7.3.4"},
            "verify": {"verify_trust": True, "verify_after_sign": False, "remote_manifest_fetch": False,
                       "ocsp_fetch": False},
            "builder": {"thumbnail": {"enabled": False}},
        })


def embed(data, mime, keys, record_id, record_hash, kind, title, parent=None):
    """Return the file with a signed manifest that points to the local record.

    Only the record's id and hash go into the file. The approver's name does not.
    """
    manifest = {
        "claim_generator_info": [{"name": "AdLabel Guard", "version": __version__}],
        "title": title, "format": mime,
        "assertions": [
            {"label": "c2pa.actions.v2", "data": {"actions": [
                {"action": "c2pa.created", "digitalSourceType": SOURCE_TYPE + SOURCE_TYPES[kind]}]}},
            {"label": ASSERTION, "data": {"record_id": record_id, "record_sha256": record_hash,
                                          "replaces": parent}},
        ],
    }
    out = io.BytesIO()
    with keys.context() as context:
        signer = c2pa.Signer.from_callback(keys.sign_raw, c2pa.C2paSigningAlg.ES256, keys.chain)
        with signer, c2pa.Builder(manifest, context) as builder:
            builder.sign(signer, mime, io.BytesIO(data), out)
    return out.getvalue()


def read(data, mime, keys):
    """Return {"state": absent | trusted | untrusted | invalid, "record_id", "record_sha256", "problems"}."""
    empty = {"state": "absent", "record_id": None, "record_sha256": None, "problems": []}
    try:
        with keys.context() as context:
            reader = c2pa.Reader.try_create(mime, io.BytesIO(data), context=context)
            if reader is None:
                return empty
            with reader:
                state = str(reader.get_validation_state()).lower()
                active = reader.get_active_manifest() or {}
                report = json.loads(reader.json())
    except c2pa.C2paError as error:
        message = str(error)
        if "ManifestNotFound" in message or "no JUMBF" in message:
            return empty
        return dict(empty, state="invalid", problems=[message[:160]])
    found = next((a["data"] for a in active.get("assertions", []) if a["label"].startswith(ASSERTION)), {})
    problems = [f["code"] for f in (report.get("validation_results", {}).get("activeManifest", {}) or {})
                .get("failure", [])]
    kind = "trusted" if state == "trusted" else "invalid" if state != "valid" else "untrusted"
    return {"state": kind, "record_id": found.get("record_id"), "record_sha256": found.get("record_sha256"),
            "problems": problems}
