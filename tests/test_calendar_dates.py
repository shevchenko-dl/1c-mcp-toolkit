import json
import unittest

from toolkit_com import ToolkitComCase


class CalendarDatesTest(ToolkitComCase):
    def test_calendar_dates(self):
        query = ('ВЫБРАТЬ ДАТАВРЕМЯ(2024, 2, 29, 23, 59, 59) КАК D, '
                 'ДАТАВРЕМЯ(2024, 3, 1, 0, 0, 0) КАК Midnight, '
                 '"2024-03-01T00:00:00Z" КАК Literal')
        command = {"tool": "execute_query", "params": {"query": query, "limit": 1}}
        raw = self.epf.ПрочитатьJSON2(json.dumps(command, ensure_ascii=False))
        result = self.epf.ВыполнитьКомандуНаСервере(raw)
        page = json.loads(self.epf.ЗаписатьJSON2(result))
        self.assertIs(page["success"], True)
        self.assertEqual(page["data"], [{
            "D": "2024-02-29T23:59:59", "Midnight": "2024-03-01T00:00:00",
            "Literal": "2024-03-01T00:00:00Z",
        }])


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
