import json

from toolkit_com import ToolkitComCase


class DiagnosticsPresetTest(ToolkitComCase):
    def test_diagnostics_preset(self):
        profile = json.loads(self.epf.ЗаписатьJSON2(self.epf.НастройкиДиагностикиMCP()))
        self.assertEqual(profile["transport"], "embedded")
        self.assertEqual(set(profile["tools"]), {"execute_query", "get_metadata", "get_event_log"})
        for key in ("allow_write", "allow_privileged", "deanonymization_api_enabled"):
            self.assertIs(profile[key], False)
