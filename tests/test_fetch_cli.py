import io
import json
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from rivalbrief import cli, fetch

FX = Path(__file__).parent / "fixtures"


class FakeContext(BaseHTTPRequestHandler):
    mode = "ok"

    def log_message(self, *a):
        pass

    def _send(self, status, body, ctype="text/markdown"):
        data = body.encode()
        self.send_response(status)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if FakeContext.mode == "limit":
            return self._send(429, json.dumps({"message": "Daily keyless quota exhausted", "error_code": "KEYLESS_LIMIT_REACHED"}), "application/json")
        name = "comp_a.md" if "flowboard" in self.path else "you.md"
        self._send(200, (FX / name).read_text(encoding="utf-8"))

    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.headers.get("authorization") != "Bearer test-key":
            return self._send(401, json.dumps({"message": "bad key"}), "application/json")
        name = "comp_a.md" if "flowboard" in body.get("url", "") else "you.md"
        self._send(200, json.dumps({"markdown": {"data": (FX / name).read_text(encoding="utf-8")}}), "application/json")


class FetchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), FakeContext)
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        FakeContext.mode = "ok"
        self.patches = [mock.patch.object(fetch, "READER", self.base + "/"), mock.patch.object(fetch, "SCRAPE", self.base + "/v1/web/scrape")]
        for p in self.patches:
            p.start()
        self.env = mock.patch.dict("os.environ", {}, clear=False)
        self.env.start()
        import os
        os.environ.pop("CONTEXT_DEV_API_KEY", None)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.env.stop()

    def test_keyless(self):
        r = fetch.fetch_markdown("flowboard.example")
        self.assertIn("FlowBoard", r.markdown)
        self.assertEqual(r.url, "https://flowboard.example")
        self.assertIn("keyless", r.via)

    def test_key_mode(self):
        r = fetch.fetch_markdown("https://tasklane.example", api_key="test-key")
        self.assertIn("Tasklane", r.markdown)
        self.assertIn("API", r.via)

    def test_limit_error(self):
        FakeContext.mode = "limit"
        with self.assertRaises(fetch.FetchError) as cm:
            fetch.fetch_markdown("https://tasklane.example")
        self.assertEqual(cm.exception.code, "KEYLESS_LIMIT_REACHED")

    def test_bad_url(self):
        with self.assertRaises(fetch.FetchError):
            fetch.normalize_url("")
        with self.assertRaises(fetch.FetchError):
            fetch.normalize_url("https://exa mple.com")

    def test_cli_live_like_compare(self):
        with tempfile.TemporaryDirectory() as d:
            out = str(Path(d) / "rep")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["compare", "--you", "https://tasklane.example", "--them", "https://flowboard.example", "--out", out])
            self.assertEqual(rc, 0)
            for ext in ("md", "html", "json", "csv"):
                self.assertTrue(Path(f"{out}.{ext}").exists(), ext)
            self.assertIn("Gaps found", buf.getvalue())

    def test_cli_limit_exit_code(self):
        FakeContext.mode = "limit"
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            rc = cli.main(["profile", "https://tasklane.example"])
        self.assertEqual(rc, 2)
        self.assertIn("CONTEXT_DEV_API_KEY", err.getvalue())

    def test_cli_offline_files(self):
        with tempfile.TemporaryDirectory() as d:
            out = str(Path(d) / "rep")
            with redirect_stdout(io.StringIO()):
                rc = cli.main(["compare", "--you-file", str(FX / "you.md"), "--you", "https://tasklane.example",
                               "--them-file", str(FX / "comp_b.md"), "--them-url", "https://kanvana.example", "--out", out, "--formats", "md"])
            self.assertEqual(rc, 0)
            self.assertIn("kanvana.example", Path(out + ".md").read_text())


if __name__ == "__main__":
    unittest.main()
