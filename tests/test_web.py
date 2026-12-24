import http.client
import json
import threading
from urllib.parse import quote

import pytest

from adlabel import web


@pytest.fixture
def server(store):
    s = web.make_server(store, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


def call(server, method, path, body=None, headers=None, token=True):
    c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=60)
    c.request(method, path, body, {**({"X-Token": server.token} if token else {}), **(headers or {})})
    r = c.getresponse()
    return r.status, r.read(), dict(r.getheaders())


def test_check_fix_report(server, creative, details):
    status, body, _ = call(server, "POST", "/check", creative)
    assert status == 200 and json.loads(body)["verdict"] == "fix"
    status, fixed, _ = call(server, "POST", "/fix", creative, {"X-Details": quote(json.dumps(details))})
    assert status == 200
    status, body, _ = call(server, "POST", "/check", fixed)
    assert json.loads(body)["metadata"]["status"] == "valid"
    status, page, _ = call(server, "POST", "/report", fixed)
    assert status == 200 and b"AI label record" in page and b"src=\"http" not in page


def test_page_cannot_talk_to_other_hosts(server):
    status, page, headers = call(server, "GET", "/")
    policy = headers["Content-Security-Policy"]
    assert status == 200 and "default-src 'none'" in policy and "connect-src 'self'" in policy
    assert b"http://" not in page and b"https://" not in page


def test_other_origins_are_refused(server, creative):
    assert call(server, "POST", "/check", creative, token=False)[0] == 403
    assert call(server, "GET", "/", headers={"Host": "evil.example"})[0] == 403


def test_bad_input_is_explained(server):
    status, body, _ = call(server, "POST", "/check", b"hello")
    assert status == 400 and "PNG" in json.loads(body)["error"]


def test_report_escapes_markup(server, creative, details):
    evil = dict(details, title="<script>alert(1)</script>")
    _, fixed, _ = call(server, "POST", "/fix", creative, {"X-Details": quote(json.dumps(evil))})
    _, page, _ = call(server, "POST", "/report", fixed)
    assert b"<script>" not in page
