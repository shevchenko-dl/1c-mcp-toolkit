import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
import os
from pathlib import Path
from unittest.mock import Mock
import tempfile
import time
import unittest

from scripts.prepare_bsp_diagnostics import ENABLED, MARKER, MODULES, SOURCE, SYNTHETIC, prepare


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

    def test_bsp_query_log_uses_metadata_only(self):
        prepare(SOURCE, self.dest)
        form = (self.dest / MODULES[1]).read_text(encoding="utf-8-sig")
        start = form.split("Функция НачатьЖурналКомандыHTTP(", 1)[1].split("КонецФункции", 1)[0]
        self.assertIn('ЭтоСборкаДиагностикиБСП() И Команда.tool = "execute_query"', start)
        self.assertLess(start.index("Возврат ТекущаяУниверсальнаяДата"), start.index("ПолучитьТекстКоманды"))
        summary = form.split("Процедура ЗаписатьИтогЗапросаБСП(", 1)[1].split("КонецПроцедуры", 1)[0]
        self.assertIn("Результат.data.Количество()", summary)
        # Статус is a form attribute with a fixed-length string and must remain unchanged.
        self.assertNotRegex(summary, r"\bСтатус\s*=")
        self.assertIn("Формат(ВремяМС", summary)
        self.assertEqual(summary.count("ДобавитьВЛог("), 1)
        for forbidden in ("ПолучитьТекстРезультата", "ЗаписатьJSON", "Результат.error", "ОписаниеОшибки"):
            self.assertNotIn(forbidden, summary)
        self.assertEqual(form.count("НачалоЖурналаМС = НачатьЖурналКомандыHTTP(Команда)"), 2)
        for channel in ("REST", "MCP"):
            self.assertIn(f'ЗаписатьРезультатКомандыHTTP(НачалоЖурналаМС, "{channel}", Результат)', form)
            self.assertIn(f'ЗаписатьИтогЗапросаБСП(НачалоЖурналаМС, "{channel}")', form)

    def test_query_original_is_conditional_but_masking_marker_is_not(self):
        form = (SOURCE / MODULES[1]).read_text(encoding="utf-8-sig")
        body = form.split("Процедура ПодготовитьОригиналЗапроса(", 1)[1].split("КонецПроцедуры", 1)[0]
        guarded, unconditional = body.split("КонецЕсли;")
        self.assertIn("Если НЕ ЭтоСборкаДиагностикиБСП() Или ПодтверждениеАнонимизации Тогда", guarded)
        self.assertIn('Вставить("_original_data_json", ЗаписатьJSON2(Результат.data))', guarded)
        self.assertIn('Вставить("_original_data_anon_marker", Истина)', unconditional)
        self.assertNotIn("ЗаписатьJSON", unconditional)

    def test_sync_rest_confirms_before_cleanup(self):
        form = (SOURCE / MODULES[1]).read_text(encoding="utf-8-sig")
        rest = form.split('ЗаписатьРезультатКомандыHTTP(НачалоЖурналаМС, "REST", Результат)', 1)[1]
        before_cleanup = rest.split("ОчиститьВнутренниеПоляPolicyВРезультатеExecuteQuery(", 1)[0]
        sync = before_cleanup.split("И НЕ ИспользоватьАсинхронноеПодключениеКомпонент И ПодтверждениеАнонимизации Тогда", 1)[1]
        check = 'ПроверитьПодтверждениеАнонимизации(Результат, ДанныеЗапроса, "", "", "rest")'
        self.assertIn("Возврат Неопределено", sync.split(check, 1)[1].split("КонецЕсли;", 1)[0])

    def test_packed_native_template(self):
        from scripts.prepare_bsp_diagnostics import PACKED_SHA256, REGEX_TEMPLATE
        from unittest.mock import patch

        binary = (SOURCE / REGEX_TEMPLATE).read_bytes()
        with patch("scripts.prepare_bsp_diagnostics.PACKED_SHA256", "0" * 64):
            with self.assertRaises(ValueError):
                prepare(SOURCE, self.dest)
        self.assertFalse(self.dest.exists())
        prepare(SOURCE, self.dest)
        self.assertEqual(hashlib.sha256((self.dest / REGEX_TEMPLATE).read_bytes()).hexdigest(), PACKED_SHA256)
        self.assertEqual((SOURCE / REGEX_TEMPLATE).read_bytes(), binary)

    def test_normal_build_has_no_unmasked_binding(self):
        prepare(SOURCE, self.dest)
        self.assertEqual((self.dest / MODULES[1]).read_bytes().count(SYNTHETIC), 1)

    def test_invalid_synthetic_database_never_published(self):
        for db in (self.dest.parent / "missing", self.dest.parent):
            with self.subTest(path=db), self.assertRaises((ValueError, FileNotFoundError)):
                prepare(SOURCE, self.dest, synthetic_ib=db)
            self.assertFalse(self.dest.exists())

    @unittest.skipUnless(os.name == "nt", "Windows file IB binding")
    def test_synthetic_build_is_bound_to_one_database(self):
        db = self.dest.parent / "synthetic lab"
        db.mkdir()
        (db / "1Cv8.1CD").touch()
        prepare(SOURCE, self.dest, synthetic_ib=db)
        form = (self.dest / MODULES[1]).read_bytes()
        binding = f'Возврат "{db.resolve()}"; // BSP_SYNTHETIC_IB'.encode()
        self.assertEqual(form.count(binding), 1)
        self.assertEqual(form.replace(binding, SYNTHETIC).replace(ENABLED, MARKER),
                         (SOURCE / MODULES[1]).read_bytes())

    def test_synthetic_marker_is_required_even_for_normal_builds(self):
        fixture = self.dest.parent / "fixture"
        for relative in MODULES:
            path = fixture / relative
            path.parent.mkdir(parents=True)
            path.write_bytes(MARKER)
        (fixture / "MCPToolkit.xml").touch()
        for bad in (b"", SYNTHETIC * 2):
            (fixture / MODULES[1]).write_bytes(MARKER + bad)
            with self.assertRaises(ValueError):
                prepare(fixture, self.dest)
            self.assertFalse(self.dest.exists())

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

    def test_queue_rearms_after_idle_and_burst(self):
        # Wait across multiple native timeouts. No session secret is required.
        with ThreadPoolExecutor(max_workers=3) as pool:
            for _ in range(2):
                time.sleep(0.65)
                replies = [pool.submit(self.request, "/health") for _ in range(6)]
                for reply in replies:
                    status, headers, _ = reply.result(timeout=12)
                    self.assertEqual(status, 401)
                    self.assertEqual(headers.get("WWW-Authenticate"), "Bearer")
        self.assertEqual(self.request("/health")[0], 401)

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
    def test_performance_profile(self):
        token = os.environ["MCP_TEST_BSP_TOKEN"]

        def post(path, args):
            status, _, text = self.request("/api/" + path, args, token)
            return status, json.loads(text)

        status, response = post("get_capabilities", {})
        self.assertEqual(status, 200)
        caps = response["data"]["capabilities"]
        policy = caps["performance"]
        self.assertIn(policy["snapshots"], ("required", "optional", "disabled"))
        self.assertIs(caps["execute_query"]["snapshot"], policy["snapshots"] != "disabled")
        self.assertIs(type(policy["masking"]), bool)
        modes = {"standard": ("optional", True), "protected": ("required", True),
                 "fast": ("disabled", False)}
        name = policy["profile"]
        if name.startswith("custom-"):
            _, snapshots, masking = name.split("-")
            self.assertIn(masking, ("masked", "raw"))
            modes[name] = (snapshots, masking == "masked")
        self.assertEqual((policy["snapshots"], policy["masking"]), modes[name])

        for snapshot in (False, True):
            args = {"query": 'ВЫБРАТЬ "profile@example.org" КАК Email', "snapshot": snapshot}
            status, result = post("execute_query", args)
            if policy["snapshots"] == ("disabled" if snapshot else "required"):
                self.assertEqual(status, 422)
                self.assertNotIn("data", result)
                continue
            try:
                self.assertEqual(status, 200)
                self.assertIs(result["success"], True)
                self.assertNotIn("_original_data_json", result)
                self.assertNotIn("_original_data_anon_marker", result)
                self.assertNotIn("_cmd_arguments_json", result)
                self.assertEqual("@example.org" not in result["data"][0]["Email"], policy["masking"])
                self.assertEqual("snapshot_id" in result, snapshot)
            finally:
                if "snapshot_id" in result:
                    release = dict(args, snapshot_id=result["snapshot_id"], release_snapshot=True)
                    self.assertTrue(post("execute_query", release)[1]["snapshot_released"])
            for key, value in (("masking", not policy["masking"]), ("profile", "fast"),
                               ("performance_profile", "fast")):
                status, error = post("execute_query", {**args, key: value})
                self.assertEqual(status, 422)
                self.assertNotIn("data", error)

    @unittest.skipUnless(os.getenv("MCP_TEST_BSP_TOKEN"), "requires a session token")
    def test_authenticated_profile(self):
        token = os.environ["MCP_TEST_BSP_TOKEN"]
        self.assertEqual(self.request("/health", token=token)[0], 200)
        self.assertEqual(self.request("/api/get_capabilities", {}, token)[0], 200)
        self.assertEqual(self.request("/api/get_access_rights", {}, token)[0], 403)
        tools = list_tools(lambda body, session=None: self.request("/mcp", body, token, session))
        self.assertCountEqual(tools, ["execute_query", "get_metadata", "get_event_log", "get_capabilities"])
