import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import tempfile
import unittest

from scripts.prepare_bsp_diagnostics import ENABLED, MARKER, MODULES, SOURCE, prepare


class BspDiagnosticsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name) / "diagnostics"

    def test_build_only_switches_both_markers(self):
        xml = prepare(SOURCE, self.dest)
        self.assertTrue(xml.is_file())
        for relative in MODULES:
            original = (SOURCE / relative).read_bytes()
            changed = (self.dest / relative).read_bytes()
            self.assertEqual(original.count(MARKER), 1)
            self.assertEqual(changed.count(ENABLED), 1)
            self.assertEqual(changed.replace(ENABLED, MARKER), original)
        with self.assertRaises(ValueError):
            prepare(SOURCE, self.dest)
        with self.assertRaises(ValueError):
            prepare(SOURCE, SOURCE / "nested")

    def test_incomplete_or_ambiguous_pair_never_published(self):
        fixture = self.dest.parent / "fixture"
        for relative in MODULES:
            path = fixture / relative
            path.parent.mkdir(parents=True)
            path.write_bytes(MARKER)
        (fixture / "MCPToolkit.xml").touch()
        for bad in (b"", ENABLED, MARKER * 2, MARKER + ENABLED):
            (fixture / MODULES[1]).write_bytes(bad)
            with self.assertRaises(ValueError):
                prepare(fixture, self.dest)
            self.assertFalse(self.dest.exists())

    def test_transport_pin(self):
        transport = SOURCE / "MCPToolkit/Templates/MCPHttpTransport/Ext/Template.bin"
        digest = hashlib.sha256(transport.read_bytes()).digest()
        self.assertIn(base64.b64encode(digest), (SOURCE / MODULES[1]).read_bytes())


@unittest.skipUnless(os.getenv("MCP_TEST_BSP_PORT"), "requires a dedicated diagnostics EPF")
class BspHttpTest(unittest.TestCase):
    """Use only against the diagnostic build on an isolated local test database."""

    def request(self, path, body=None, token=None):
        port = int(os.environ["MCP_TEST_BSP_PORT"])
        self.assertIn(port, range(1, 65536))
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
            if token:
                headers["Authorization"] = "Bearer " + token
            data = None if body is None else json.dumps(body).encode()
            conn.request("GET" if data is None else "POST", path, data, headers)
            reply = conn.getresponse()
            return reply.status, reply.getheader("WWW-Authenticate"), reply.read().decode("utf-8-sig")
        finally:
            conn.close()

    def test_auth_required(self):
        for path, args in [
            ("/health", None),
            ("/api/get_capabilities", {}),
            ("/api/execute_query", {"query": "ВЫБРАТЬ 1 КАК Номер"}),
            ("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}),
        ]:
            for token in (None, "invalid-test-value"):
                with self.subTest(path=path, supplied=bool(token)):
                    status, challenge, _ = self.request(path, args, token)
                    self.assertEqual(status, 401)
                    self.assertEqual(challenge, "Bearer")

    @unittest.skipUnless(os.getenv("MCP_TEST_BSP_TOKEN"), "requires a session token")
    def test_authenticated_profile(self):
        token = os.environ["MCP_TEST_BSP_TOKEN"]
        self.assertEqual(self.request("/health", token=token)[0], 200)
        self.assertEqual(self.request("/api/get_capabilities", {}, token)[0], 200)
        self.assertEqual(self.request("/api/get_access_rights", {}, token)[0], 403)
        args = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        status, _, text = self.request("/mcp", args, token)
        self.assertEqual(status, 200)
        payload = next((line[5:].strip() for line in text.splitlines() if line.startswith("data:")), text)
        tools = json.loads(payload)["result"]["tools"]
        self.assertCountEqual([tool["name"] for tool in tools],
                              ["execute_query", "get_metadata", "get_event_log", "get_capabilities"])
