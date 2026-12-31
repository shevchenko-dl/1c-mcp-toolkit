"""Opt-in Windows integration test. Writes synthetic events to a disposable file IB.

Set MCP_TEST_LOG_IB to its directory and MCP_TEST_EPF to the locally built EPF.
Requires pywin32 and a registered V83.COMConnector.
"""
import json
import os
import time
import unittest
import uuid
from datetime import datetime
from pathlib import Path


@unittest.skipUnless(os.getenv("MCP_TEST_LOG_IB") and os.getenv("MCP_TEST_EPF"),
                     "Needs a disposable local IB and a trusted EPF")
class EventLogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from win32com.client import Dispatch

        directory = Path(os.environ["MCP_TEST_LOG_IB"]).resolve(strict=True)
        if not (directory / "1Cv8.1CD").is_file() or ";" in str(directory):
            raise ValueError("Expected a file IB directory")
        cls.db = Dispatch("V83.COMConnector").Connect(f'File="{directory}";')
        # COM cannot show a confirmation dialog. Only pass a trusted local build.
        protection = cls.db.NewObject("ОписаниеЗащитыОтОпасныхДействий")
        protection.ПредупреждатьОбОпасныхДействиях = False
        cls.epf = cls.db.ExternalDataProcessors.Create(
            str(Path(os.environ["MCP_TEST_EPF"]).resolve(strict=True)), True, protection)

    def read(self, **args):
        command = self.epf.ПрочитатьJSON2(json.dumps({"tool": "get_event_log", "params": args}))
        result = self.epf.ВыполнитьКомандуНаСервере(command)
        return json.loads(self.epf.ЗаписатьJSON2(result))

    def test_same_second(self):
        prefix = "ToolkitTest." + uuid.uuid4().hex[:8] + "."
        events = [prefix + suffix for suffix in "ABC"]
        while time.time() % 1 > 0.2:
            time.sleep(0.02)
        start = datetime.now().isoformat(timespec="seconds")
        for event in events:
            self.db.ЗаписьЖурналаРегистрации(event)
        time.sleep(1)
        args = dict(events=events, start_date=start, end_date=datetime.now().isoformat(timespec="seconds"))
        full = self.read(**args)
        self.assertEqual([x["event"] for x in full["data"]], events)
        self.assertEqual(len({x["date"] for x in full["data"]}), 1)
        for index, event in enumerate(events):
            page = self.read(limit=1, **args)
            self.assertEqual([x["event"] for x in page["data"]], [event])
            self.assertEqual(page["next_same_second_offset"], index + 1)
            self.assertIs(page["has_more"], index < 2)
            args.update(start_date=page["last_date"], same_second_offset=index + 1)
        self.assertEqual(self.read(**args)["data"], [])
        args["same_second_offset"] = 4
        self.assertIs(self.read(**args)["success"], False)
