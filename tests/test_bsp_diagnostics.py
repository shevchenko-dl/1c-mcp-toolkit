import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
from unittest.mock import Mock
import tempfile
import unittest

from scripts.prepare_bsp_diagnostics import ENABLED, MARKER, MODULES, SOURCE, prepare


PROTOCOL = "2025-06-18"


def rpc_result(text, request_id):
    """Match the response ID in JSON or a stream of multiline SSE messages."""
    if text.lstrip().startswith("{"):
        messages = [text]
    else:
        messages = []
        for event in text.replace("\r\n", "\n").split("\n\n"):
            data = [line[5:].removeprefix(" ") for line in event.splitlines() if line.startswith("data:")]
            if data:
                messages.append("\n".join(data))
    for message in messages:
        reply = json.loads(message)
        if reply.get("id") == request_id:
            return reply["result"]
    raise AssertionError("Missing JSON-RPC response")


def list_tools(post):
    """Start a new Streamable HTTP session before tools/list."""
    params = {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "bsp-test", "version": "1"}}
    status, headers, body = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": params})
    if status != 200 or rpc_result(body, 1)["protocolVersion"] != PROTOCOL:
        raise AssertionError("Unexpected initialize response")
    session = headers.get("Mcp-Session-Id")
    if not session:
        raise AssertionError("Missing MCP session ID")
    status, _, _ = post({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}, session)
    if status != 202:
        raise AssertionError("Initialization notification not accepted")
    status, _, body = post({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, session)
    if status != 200:
        raise AssertionError("tools/list failed")
    return [tool["name"] for tool in rpc_result(body, 2)["tools"]]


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

    def test_initialize_then_multiline_list(self):
        init = json.dumps({"id": 1, "result": {"protocolVersion": PROTOCOL}})
        listing = ('event: message\r\ndata: {"method":"notice"}\r\n\r\n'
                   'event: message\r\ndata: {"id":2,\r\ndata: "result":{"tools":[{"name":"execute_query"}]}}\r\n\r\n')
        post = Mock(side_effect=[
            (200, {"Mcp-Session-Id": "example"}, init), (202, {}, ""), (200, {}, listing)
        ])
        self.assertEqual(list_tools(post), ["execute_query"])
        calls = post.call_args_list
        self.assertEqual([call.args[0]["method"] for call in calls],
                         ["initialize", "notifications/initialized", "tools/list"])
        self.assertNotIn("id", calls[1].args[0])
        self.assertEqual([call.args[1] for call in calls[1:]], ["example", "example"])
        with self.assertRaisesRegex(AssertionError, "Missing MCP session"):
            list_tools(Mock(return_value=(200, {}, init)))

    def test_transport_pin(self):
        transport = SOURCE / "MCPToolkit/Templates/MCPHttpTransport/Ext/Template.bin"
        digest = hashlib.sha256(transport.read_bytes()).digest()
        self.assertIn(base64.b64encode(digest), (SOURCE / MODULES[1]).read_bytes())


@unittest.skipUnless(os.getenv("MCP_TEST_BSP_PORT"), "requires a dedicated diagnostics EPF")
class BspHttpTest(unittest.TestCase):
    """Use only against the diagnostic build on an isolated local test database."""

    def request(self, path, body=None, token=None, session=None):
        port = int(os.environ["MCP_TEST_BSP_PORT"])
        self.assertIn(port, range(1, 65536))
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
            if session:
                headers["Mcp-Session-Id"] = session
                headers["MCP-Protocol-Version"] = PROTOCOL
            if token:
                headers["Authorization"] = "Bearer " + token
            data = None if body is None else json.dumps(body).encode()
            conn.request("GET" if data is None else "POST", path, data, headers)
            reply = conn.getresponse()
            return reply.status, reply.headers, reply.read().decode("utf-8-sig")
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
                    status, headers, _ = self.request(path, args, token)
                    self.assertEqual(status, 401)
                    self.assertEqual(headers.get("WWW-Authenticate"), "Bearer")

    @unittest.skipUnless(os.getenv("MCP_TEST_BSP_TOKEN"), "requires a session token")
    def test_authenticated_profile(self):
        token = os.environ["MCP_TEST_BSP_TOKEN"]
        self.assertEqual(self.request("/health", token=token)[0], 200)
        self.assertEqual(self.request("/api/get_capabilities", {}, token)[0], 200)
        self.assertEqual(self.request("/api/get_access_rights", {}, token)[0], 403)
        tools = list_tools(lambda body, session=None: self.request("/mcp", body, token, session))
        self.assertCountEqual(tools, ["execute_query", "get_metadata", "get_event_log", "get_capabilities"])
