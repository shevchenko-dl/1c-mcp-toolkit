"""Proxy tests and optional integration tests against a local test IB.

Run: python -m unittest discover -s tests (with proxy dependencies installed)
For integration tests set MCP_TEST_PORT and use JSON responses.
Optional: MCP_TEST_TOKEN for an embedded server. No application data is accessed.
"""

import json
import os
import unittest
from http.client import HTTPConnection


def query_for_rows(size):
    # Four decimal digits give 0..9999 without configuration-specific tables.
    digits = " ОБЪЕДИНИТЬ ВСЕ ".join(f"ВЫБРАТЬ {i} КАК Цифра" for i in range(10))
    tables = ", ".join(f"({digits}) КАК Т{i}" for i in range(4))
    number = " + ".join(f"Т{i}.Цифра * {10**i}" for i in range(4))
    return (f"ВЫБРАТЬ {number} КАК Номер ИЗ {tables} "
            f"ГДЕ {number} < {size} УПОРЯДОЧИТЬ ПО Номер")


class QueryPageProxyTest(unittest.TestCase):
    def test_offset_validation(self):
        from onec_mcp_toolkit_proxy.tools import ExecuteQueryParams

        query = "ВЫБРАТЬ 1 КАК Номер"
        self.assertEqual(ExecuteQueryParams(query=query).offset, 0)
        for value in (0, 1.0, 1_000_000):
            self.assertEqual(ExecuteQueryParams(query=query, offset=value).offset, value)
        for value in (-1, 1_000_001, 0.5, True, "1", None, [], {}):
            with self.subTest(offset=value), self.assertRaises(ValueError):
                ExecuteQueryParams(query=query, offset=value)

    def test_snapshot_validation(self):
        from onec_mcp_toolkit_proxy.tools import ExecuteQueryParams

        for change in (dict(snapshot=True, offset=1), dict(snapshot_id="a" * 36),
                       dict(snapshot=True, release_snapshot=True), dict(snapshot="true"),
                       dict(snapshot=True, snapshot_id="oops")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                ExecuteQueryParams(query="ВЫБРАТЬ 1", **change)

    def test_page_confirmation(self):
        from onec_mcp_toolkit_proxy.mcp_handler import _matches_query_page

        legacy = dict(success=True, data=[{"Номер": 0}], limit=1, returned=1,
                      truncated=True, has_more=True)
        self.assertFalse(_matches_query_page(legacy, 1, 1))
        page = dict(legacy, offset=1, next_offset=2)
        self.assertTrue(_matches_query_page(page, 1, 1))
        for change in (dict(offset=0), dict(next_offset=1), dict(returned=0),
                       dict(truncated=False), dict(limit=2), dict(data=[], returned=0, next_offset=1)):
            with self.subTest(change=change):
                self.assertFalse(_matches_query_page({**page, **change}, 1, 1))


class DateSerializationTest(unittest.TestCase):
    def test_calendar_dates_in_all_bsl_serializers(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1] / "1c"
        modules = (
            "MCPToolkit/MCPToolkit/Ext/ObjectModule.bsl",
            "MCPToolkit/MCPToolkit/Forms/Форма/Ext/Form/Module.bsl",
            "MCPToolkit/MCPToolkit/Forms/ФормаНастройкиТочнойАнонимизации/Ext/Form/Module.bsl",
            "MCPToolkitLauncher/MCPToolkitLauncher/Forms/Форма/Ext/Form/Module.bsl",
        )
        for module in modules:
            with self.subTest(module=module):
                lines = (root / module).read_text(encoding="utf-8-sig").splitlines()
                expressions = [line.strip() for line in lines if "ДФ=yyyy-MM-ddTHH:mm:ss; ДП=" in line]
                self.assertEqual(expressions, [
                    'Возврат """" + Формат(Значение, "ДФ=yyyy-MM-ddTHH:mm:ss; ДП=") + """";'
                ])


class ExecuteQueryTest(unittest.TestCase):
    def test_json_response_with_source(self):
        query = (r'ВЫБРАТЬ ИСТИНА КАК ДаНет, -12345.125 КАК Число, '
                 r'"Лёд\путь ""тест""" КАК Текст, "" КАК Пусто')
        expected = [{"ДаНет": True, "Число": -12345.125, "Текст": 'Лёд\\путь "тест"', "Пусто": ""}]
        source = None
        for snapshot in (False, True):
            with self.subTest(snapshot=snapshot):
                args = dict(query=query, snapshot=snapshot, include_schema=True)
                page = self.execute(args)
                try:
                    self.assertIs(page["success"], True)
                    self.assertEqual(page["data"], expected)
                    self.assertIs(page["data"][0]["ДаНет"], True)
                    self.assertIn("schema", page)
                    self.assertTrue(page["connection_id"])
                    if source is not None:
                        self.assertEqual(page["connection_id"], source)
                    source = page["connection_id"]
                    self.assertFalse({"_original_data_json", "_original_data_anon_marker"} & page.keys())
                finally:
                    if page.get("snapshot_id"):
                        release = dict(args, snapshot_id=page["snapshot_id"], release_snapshot=True)
                        self.assertIs(self.execute(release)["snapshot_released"], True)

    def test_calendar_dates(self):
        query = ('ВЫБРАТЬ ДАТАВРЕМЯ(2024, 2, 29, 23, 59, 59) КАК D, '
                 'ДАТАВРЕМЯ(2024, 3, 1, 0, 0, 0) КАК Midnight, '
                 '"2024-03-01T00:00:00Z" КАК Literal')
        for snapshot in (False, True):
            with self.subTest(snapshot=snapshot):
                args = dict(query=query, limit=1)
                if snapshot:
                    args["snapshot"] = True
                page = self.execute(args)
                try:
                    self.assertIs(page["success"], True)
                    self.assertEqual(page["data"], [{
                        "D": "2024-02-29T23:59:59", "Midnight": "2024-03-01T00:00:00",
                        "Literal": "2024-03-01T00:00:00Z",
                    }])
                finally:
                    if page.get("snapshot_id"):
                        release = dict(args, snapshot_id=page["snapshot_id"], release_snapshot=True)
                        self.assertIs(self.execute(release)["snapshot_released"], True)

    def execute(self, args, expected_status=200):
        port = os.environ.get("MCP_TEST_PORT")
        if not port:
            self.skipTest("Set MCP_TEST_PORT to run against a local test IB")
        headers = {"Content-Type": "application/json"}
        if token := os.environ.get("MCP_TEST_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
        conn = HTTPConnection("127.0.0.1", int(port), timeout=30)
        try:
            conn.request("POST", "/api/execute_query", json.dumps(args).encode(), headers)
            response = conn.getresponse()
            # Server-host mode reports validation errors in a 200 response.
            if expected_status == 422 and response.status == 200:
                body = json.load(response)
                self.assertIs(body["success"], False)
                self.assertTrue(body["error"])
                self.assertNotIn("data", body)
                return body
            self.assertEqual(response.status, expected_status)
            return json.load(response)
        finally:
            conn.close()

    def test_limit(self):
        for limit in (1, None, 1000):
            effective = limit if limit is not None else 100
            for size in (effective - 1, effective, effective + 1):
                for schema in (False, True):
                    with self.subTest(limit=limit, size=size, schema=schema):
                        args = {"query": query_for_rows(size), "include_schema": schema}
                        if limit is not None:
                            args["limit"] = limit
                        result = self.execute(args)
                        self.assertIs(result["success"], True, result.get("error"))
                        self.assertEqual(result["limit"], effective)
                        self.assertEqual(result["returned"], min(size, effective))
                        self.assertEqual(result["offset"], 0)
                        self.assertEqual(result["next_offset"], result["returned"])
                        self.assertIs(result["truncated"], size > effective)
                        self.assertIs(result["has_more"], size > effective)
                        self.assertEqual(result["data"], [
                            {"Номер": i} for i in range(min(size, effective))
                        ])
                        self.assertEqual("schema" in result, schema)
                        if schema:
                            self.assertEqual(result["schema"]["columns"][0]["name"], "Номер")

    def test_pages(self):
        for size, limits in [(2992, [1000, 1000, 1000]), (6, [1, 3, 2])]:
            # The first sort key is deliberately non-unique.
            query = query_for_rows(size).replace("ПО Номер", "ПО Т3.Цифра, Номер")
            rows = []
            offset = 0
            for limit in limits:
                args = {"query": query, "offset": offset, "limit": limit}
                page = self.execute(args)
                self.assertIs(page["success"], True, page.get("error"))
                self.assertEqual(page["offset"], len(rows))
                self.assertEqual(page["limit"], limit)
                self.assertEqual(page["returned"], len(page["data"]))
                self.assertEqual(page["returned"], min(size - offset, limit))
                rows.extend(page["data"])
                self.assertEqual(page["next_offset"], len(rows))
                self.assertIs(page["has_more"], len(rows) < size)
                self.assertIs(page["truncated"], page["has_more"])
                if page["has_more"]:
                    offset = page["next_offset"]
            self.assertEqual(rows, [{"Номер": i} for i in range(size)])

    def test_repeat_and_duplicates(self):
        query = ("ВЫБРАТЬ 5 КАК Номер ОБЪЕДИНИТЬ ВСЕ ВЫБРАТЬ 5 "
                 "ОБЪЕДИНИТЬ ВСЕ ВЫБРАТЬ 6 УПОРЯДОЧИТЬ ПО Номер")
        args = {"query": query, "offset": 1, "limit": 1, "include_schema": True}
        page = self.execute(args)
        self.assertEqual(page["data"], [{"Номер": 5}])
        self.assertEqual(page["schema"]["columns"][0]["name"], "Номер")
        self.assertIs(page["has_more"], True)
        self.assertEqual(page["next_offset"], 2)
        again = self.execute(args)
        for key in ("data", "schema", "offset", "next_offset", "has_more"):
            self.assertEqual(again[key], page[key])

    def test_empty_page(self):
        query = query_for_rows(3).replace("ВЫБРАТЬ ", "ВЫБРАТЬ ПЕРВЫЕ 1 ", 1)
        for offset in (1, 2, 1_000_000):
            page = self.execute({"query": query, "offset": offset, "include_schema": True})
            self.assertIs(page["success"], True, page.get("error"))
            self.assertEqual(page["offset"], offset)
            self.assertEqual(page["next_offset"], offset)
            self.assertEqual(page["returned"], 0)
            self.assertEqual(page["data"], [])
            self.assertIn("schema", page)
            self.assertIs(page["has_more"], False)
            self.assertIs(page["truncated"], False)

    def test_invalid_offset(self):
        for value in (-1, 1_000_001, 0.5, True, "1", None, [], {}):
            with self.subTest(offset=value):
                self.execute({"query": "ВЫБРАТЬ 1 КАК Номер", "offset": value}, expected_status=422)

    def test_snapshot(self):
        args = dict(query=query_for_rows(2992), snapshot=True, limit=1000, include_schema=True)
        first = self.execute(args)
        self.assertIs(first["success"], True, first.get("error"))
        self.assertEqual(first["count"], 2992)
        args["snapshot_id"] = first["snapshot_id"]
        rows = []
        try:
            for offset in (0, 1000, 2000):
                page = self.execute(dict(args, offset=offset))
                self.assertEqual(page["snapshot_id"], first["snapshot_id"])
                self.assertEqual(page["connection_id"], first["connection_id"])
                self.assertEqual(page["offset"], len(rows))
                self.assertEqual(page["schema"], first["schema"])
                self.assertIs(page["has_more"], offset != 2000)
                rows.extend(page["data"])
            self.assertEqual(rows, [{"Номер": i} for i in range(2992)])
            self.assertEqual(self.execute(args)["data"], first["data"])
            changed = self.execute(dict(args, query=query_for_rows(3)))
            self.assertIs(changed["success"], False)
        finally:
            self.assertIs(self.execute(dict(args, release_snapshot=True))["snapshot_released"], True)
        self.assertIs(self.execute(args)["success"], False)

    def test_query_error(self):
        result = self.execute({"query": "ВЫБРАТЬ (", "offset": 1})
        self.assertIs(result["success"], False)
        self.assertTrue(result["error"])
        for field in ("limit", "returned", "truncated", "has_more", "offset", "next_offset"):
            self.assertNotIn(field, result)
