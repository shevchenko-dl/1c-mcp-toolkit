"""Optional 1C COM tests for an isolated file IB and a trusted EPF.

Set MCP_TEST_LOG_IB to the IB directory and MCP_TEST_EPF to the local build.
Requires Windows, pywin32 and V83.COMConnector.
"""
import os
import unittest
from pathlib import Path


@unittest.skipUnless(os.getenv("MCP_TEST_LOG_IB") and os.getenv("MCP_TEST_EPF"),
                     "Needs a disposable local IB and a trusted EPF")
class ToolkitComCase(unittest.TestCase):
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
