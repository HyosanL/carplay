import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from sim import server
from zkfw import image

REFS = Path(__file__).resolve().parent.parent / "references"


@pytest.fixture(scope="module")
def tree(tmp_path_factory):
    d = tmp_path_factory.mktemp("tree")
    image.unpack(REFS / "User Configurated Version(UI).img", d)
    return d


@pytest.fixture()
def client(tree):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(tree))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    conn = HTTPConnection("127.0.0.1", httpd.server_address[1])
    yield conn
    conn.close()
    httpd.shutdown()


def _get(conn, path):
    conn.request("GET", path)
    r = conn.getresponse()
    return r.status, r.read()


def test_layout_route(client):
    status, body = _get(client, "/api/layout")
    assert status == 200
    assert json.loads(body)["resolution"] == {"height": 720, "width": 1920}


def test_translations_route(client):
    status, body = _get(client, "/api/translations?lang=en_US")
    assert status == 200
    assert json.loads(body)["set_menu"] == "Settings"


def test_asset_route_and_traversal_guard(client):
    status, body = _get(client, "/ui/HomePage/home_icon_carinfo_n.png")
    assert status == 200 and body[:8] == b"\x89PNG\r\n\x1a\n"
    status, _ = _get(client, "/ui/../../etc/passwd")
    assert status in (403, 404)


def test_manifest_route(client):
    status, body = _get(client, "/api/assets-manifest")
    assert status == 200
    assert "HomePage/home_icon_carinfo_n.png" in json.loads(body)
