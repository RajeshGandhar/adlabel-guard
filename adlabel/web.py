"""The local web app. It listens on 127.0.0.1 only and the page may not load or send anything elsewhere."""

import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

from . import core, media, report
from .store import Tampered

PAGE = Path(__file__).parent / "data" / "app.html"
FONT = Path(__file__).parent / "data" / "fonts" / "Mukta-SemiBold.ttf"
MAX_BYTES = 200 * 1024 * 1024
POLICY = ("default-src 'none'; script-src 'nonce-{n}'; style-src 'nonce-{n}'; img-src 'self' data: blob:; "
          "media-src blob:; font-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; "
          "frame-ancestors 'none'")


def _public(result):
    """What the page needs. Paths, keys and fingerprints stay out."""
    keep = ("type", "size", "duration", "label", "metadata", "match", "rules", "verdict", "verdict_text", "record")
    return {k: result[k] for k in keep}


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "AdLabelGuard", ""

    def log_message(self, *args):
        pass

    def _send(self, status, body, mime="application/json", extra=()):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in extra:
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _local(self):
        """Refuse other host names, so a website cannot reach this server through DNS tricks."""
        return self.headers.get("Host") in self.server.hosts

    def do_GET(self):
        if not self._local():
            return self._send(403, {"error": "Open the app at the address printed in the terminal."})
        if self.path == "/":
            nonce = secrets.token_urlsafe(16)
            page = PAGE.read_text(encoding="utf-8").replace("{{nonce}}", nonce).replace("{{token}}", self.server.token)
            return self._send(200, page.encode(), "text/html; charset=utf-8",
                              [("Content-Security-Policy", POLICY.format(n=nonce))])
        if self.path == "/font.ttf":
            return self._send(200, FONT.read_bytes(), "font/ttf")
        self._send(404, {"error": "Not found."})

    def _refuse(self, status, message, unread):
        """Read what the browser is still sending, or it sees a dropped connection instead of the reason."""
        self.close_connection = True
        while unread > 0 and (part := self.rfile.read(min(unread, 1 << 20))):
            unread -= len(part)
        self._send(status, {"error": message})

    def do_POST(self):
        length = self.headers.get("Content-Length") or ""
        size = int(length) if length.isdecimal() else 0
        if not self._local() or not secrets.compare_digest(self.headers.get("X-Token") or "", self.server.token):
            return self._refuse(403, "Reload the page and try again.", min(size, MAX_BYTES))
        if not 0 < size <= MAX_BYTES:
            return self._refuse(413, "The file is empty or larger than 200 MB.", min(size, 2 * MAX_BYTES))
        data = self.rfile.read(size)
        try:
            with self.server.lock:  # one file at a time keeps memory use low
                if self.path == "/check":
                    return self._send(200, _public(core.check(data, self.server.store)))
                if self.path == "/report":
                    text = report.page(data, core.check(data, self.server.store))
                    return self._send(200, text.encode(), "text/html; charset=utf-8")
                if self.path == "/fix":
                    details = json.loads(unquote(self.headers.get("X-Details") or "null"))
                    out, record = core.fix(data, self.server.store, details)
                    return self._send(200, out, media.kind(out), [("X-Record", quote(record["id"]))])
            self._send(404, {"error": "Not found."})
        except (media.Unsupported, ValueError, Tampered) as error:
            self._send(400, {"error": str(error)})


def make_server(store, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.store, server.token, server.lock = store, secrets.token_urlsafe(24), threading.Lock()
    server.hosts = {f"127.0.0.1:{server.server_port}", f"localhost:{server.server_port}"}
    return server


def serve(store, port=8765, open_browser=True):
    server = make_server(store, port)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"AdLabel Guard is running at {url}\nFiles stay on this computer. Press Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
