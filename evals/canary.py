"""Check 6. Run the whole tool and prove that no file leaves the computer.

A child process signs, stresses, checks, fixes and uses the web app, including a hostile
file whose metadata points to a web address. Three independent observers watch it:
  1. a Python audit hook inside the child records every connect, send and name lookup;
  2. the parent samples the operating system's connection table for the child;
  3. a canary web server waits at the address inside the hostile file.
Only the app's own page on 127.0.0.1 may appear.

A test that cannot fail proves nothing, so the same observers are then pointed at two
real leaks: a Python upload, and the C2PA library with its default settings, which does
fetch the address. Both must be seen.
"""

import http.client
import io
import json
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

from .common import DETAILS, ROOT, save, timed

EVENTS = []


def _hook(event, args):
    if event in ("socket.connect", "socket.sendto"):
        EVENTS.append([event, list(args[1]) if isinstance(args[1], tuple) else str(args[1])])
    elif event == "socket.getaddrinfo":
        EVENTS.append([event, [str(args[0]), args[1]]])


def hostile(port):
    """A picture that carries only a link to its metadata, at the canary's address."""
    import c2pa

    from adlabel import media
    from adlabel.provenance import Keys

    from . import creatives

    with tempfile.TemporaryDirectory() as folder:
        keys = Keys(folder)
        picture = media.encode(creatives.make(1, 2, (300, 250)), "image/jpeg")
        out = io.BytesIO()
        manifest = {"claim_generator_info": [{"name": "canary"}], "assertions": [
            {"label": "c2pa.actions.v2", "data": {"actions": [{
                "action": "c2pa.created",
                "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/digitalCreation"}]}}]}
        with keys.context() as context:
            signer = c2pa.Signer.from_callback(keys.sign_raw, c2pa.C2paSigningAlg.ES256, keys.chain)
            with signer, c2pa.Builder(manifest, context) as builder:
                builder.set_no_embed()
                builder.set_remote_url(f"http://127.0.0.1:{port}/manifest-CANARY.c2pa")
                builder.sign(signer, "image/jpeg", io.BytesIO(picture), out)
        assert b"manifest-CANARY" in out.getvalue()
        return out.getvalue()


def child(mode, port, folder):
    sys.addaudithook(_hook)
    from adlabel import core, media, report, stress, web
    from adlabel.store import Store

    from . import creatives

    bad, did, own = (Path(folder) / "hostile.jpg").read_bytes(), [], None
    if mode == "work":
        store = Store(Path(folder) / "store")
        signed, _ = core.sign(media.encode(creatives.make(60, 61, (300, 250)), "image/png"), DETAILS, store)
        for name, _, copy in stress.run(signed):
            result = core.check(copy, store)
            did.append(name)
        report.page(copy, result)
        core.fix(copy, store)
        clip, _ = core.sign(media.make_video([creatives.make(70, 71, (320, 240))] * 6), DETAILS, store)
        core.check(clip, store)
        core.check(bad, store)
        server = web.make_server(store, 0)
        own = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for method, path, body in (("GET", "/", None), ("POST", "/check", bad), ("POST", "/check", signed),
                                   ("POST", "/fix", bad), ("POST", "/report", signed)):
            c = http.client.HTTPConnection("127.0.0.1", own, timeout=60)
            c.request(method, path, body, {"X-Token": server.token, "X-Details": quote(json.dumps(DETAILS))})
            answer = c.getresponse()
            answer.read()
            assert answer.status == 200, (path, answer.status)
            did.append(f"web {path}")
        server.shutdown()
        did += ["sign", "check", "fix", "report", "video", "hostile file"]
    elif mode == "leak_python":
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request("POST", "/upload", bad)
        c.getresponse().read()
    elif mode == "leak_c2pa":
        import c2pa
        try:
            c2pa.Reader("image/jpeg", io.BytesIO(bad)).close()
        except c2pa.C2paError:
            pass
    print("RESULT" + json.dumps({"events": EVENTS, "own_port": own, "did": sorted(set(did))}))


class Canary(BaseHTTPRequestHandler):
    hits = []

    def _any(self):
        size = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(size)
        Canary.hits.append([self.command, self.path, size])
        time.sleep(0.4)  # long enough for the connection sampler to see it
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_HEAD = do_PUT = _any

    def log_message(self, *args):
        pass


def observe(mode, port, folder):
    import psutil

    Canary.hits, seen, samples = [], set(), 0
    process = subprocess.Popen([sys.executable, "-m", "evals.canary", "child", mode, str(port), folder], cwd=ROOT,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    lines = []
    reader = threading.Thread(target=lambda: lines.extend(process.communicate()))
    reader.start()
    parent = psutil.Process(process.pid)
    while reader.is_alive():
        try:
            for p in [parent, *parent.children(recursive=True)]:
                for c in p.net_connections("inet"):
                    if c.raddr:
                        seen.add((c.raddr.ip, c.raddr.port, c.laddr.port))
            samples += 1
        except psutil.Error:
            pass
        time.sleep(0.02)
    if process.returncode:
        raise RuntimeError(lines[1][-2000:])
    out = json.loads(lines[0][lines[0].index("RESULT") + 6:])
    own = out["own_port"]
    outside = sorted({f"{ip}:{rport}" for ip, rport, lport in seen
                      if not (ip in ("127.0.0.1", "::1") and own and own in (rport, lport))})
    python = [e for e in out["events"] if not (e[1][0] in ("127.0.0.1", "localhost") and own and e[1][1] == own)]
    print(f"{mode}: {samples} looks at the connection table")

    # Port numbers change on every run, so they are left out of the saved result.
    return {"mode": mode, "canary_requests": sorted({tuple(h[:2]) for h in Canary.hits}),
            "outside_connections": [o.replace(f":{port}", ":CANARY") for o in outside],
            "python_network_calls": [[event, [a[0], "CANARY" if a[1] == port else a[1]]] for event, a in python],
            "did": out["did"]}


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Canary)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_port
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        (Path(folder) / "hostile.jpg").write_bytes(hostile(port))
        work, python, native = (observe(m, port, folder) for m in ("work", "leak_python", "leak_c2pa"))
    server.shutdown()
    leaks = len(work["canary_requests"]) + len(work["outside_connections"]) + len(work["python_network_calls"])
    controls = {
        "python_upload_seen": bool(python["canary_requests"] and python["outside_connections"]
                                   and python["python_network_calls"]),
        "c2pa_default_fetch_seen": bool(native["canary_requests"] and native["outside_connections"]),
    }
    summary = {"leaks": leaks, "controls": controls, "passed": leaks == 0 and all(controls.values()),
               "steps_exercised": len(work["did"])}
    save("network", {"summary": summary, "work": work, "leak_python": python, "leak_c2pa": native})
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        timed(main)
