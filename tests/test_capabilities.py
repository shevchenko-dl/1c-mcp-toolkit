import json

from toolkit_com import ToolkitComCase


class CapabilitiesTest(ToolkitComCase):
    def test_capabilities(self):
        args = self.epf.ПрочитатьJSON2("{}")
        self.assertFalse(self.epf.ПроверитьИНормализоватьАргументыИнструмента("get_capabilities", args))
        cmd = self.epf.ПрочитатьJSON2('{"tool":"get_capabilities","params":{}}')
        result = self.epf.ВыполнитьКомандуНаСервере(cmd)
        data = json.loads(self.epf.ЗаписатьJSON2(result))["data"]
        self.assertTrue(data["toolkit_version"])
        self.assertTrue(data["capabilities"]["get_event_log"]["transaction_id"])
        self.assertEqual(data["capabilities"]["execute_query"]["max_offset"], 1_000_000)
