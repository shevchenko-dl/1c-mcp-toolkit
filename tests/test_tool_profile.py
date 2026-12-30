import os
import subprocess
import sys
import unittest
from unittest.mock import patch


class ProfileTest(unittest.TestCase):
    def test_invalid_profile(self):
        from onec_mcp_toolkit_proxy.config import Settings
        with patch.dict(os.environ, TOOL_PROFILE="diagnostic"), self.assertRaises(ValueError):
            Settings()

    def test_diagnostics(self):
        # The proxy registers routes and FastMCP tools at import time.
        code = """
import asyncio
from onec_mcp_toolkit_proxy.server import routes, settings
from onec_mcp_toolkit_proxy.mcp_handler import mcp, _execute_1c_command
expected = {"execute_query", "get_event_log", "get_metadata", "get_capabilities"}
assert {r.path[5:] for r in routes if r.path.startswith('/api/')} == expected
assert "/1c/anonymization_mappings" not in {r.path for r in routes}
assert {t.name for t in asyncio.run(mcp.list_tools())} == expected
assert not settings.deanonymization_api_enabled
for tool in ('execute_code', 'get_screenshot', 'restart_1c_session', 'close_1c_session',
             'submit_for_deanonymization', 'unknown'):
    result = asyncio.run(_execute_1c_command(tool, {}))
    assert result['success'] is False and 'diagnostics' in result['error']
"""
        subprocess.run([sys.executable, "-c", code], check=True, timeout=30,
                       env={**os.environ, "TOOL_PROFILE": "diagnostics",
                            "DEANONYMIZATION_API_ENABLED": "true"})
